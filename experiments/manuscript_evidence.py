"""Build independently checked manuscript tables and compact plot inputs from ledgers."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from experiments.wb111_analysis import weights

WB112 = Path("outputs/wb112")
POLICIES = {
    "P0": "Immediate commitment",
    "P1": "Best fixed one-probe",
    "P2": "Best fixed two-probe",
    "P3": "Best nonadaptive",
    "P4": "Adaptive experimentation",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emit_table(root, table, title, frame, compact=None, note=""):
    frame.to_csv(root / f"{table}.csv", index=False)
    display = frame if compact is None else compact
    columns = list(display)
    rows = []
    for row in display.itertuples(index=False, name=None):
        cells = [
            "—" if pd.isna(v) else f"{v:.6g}" if isinstance(v, float) else str(v)
            for v in row
        ]
        rows.append("| " + " | ".join(cells) + " |")
    (root / f"{table}.md").write_text(
        f"# {table} — {title}\n\n{note}"
        + "| "
        + " | ".join(columns)
        + " |\n"
        + "| "
        + " | ".join("---" for _ in columns)
        + " |\n"
        + "\n".join(rows)
        + "\n"
    )


def read_treatment(tag, source, archive_root=Path("."), ledger_path=None):
    path = archive_root / source if ledger_path is None else ledger_path
    data = json.loads(path.read_text())
    cfg = data["config"]
    d1, d2, d3 = (cfg["tiers"][key] for key in ("d1", "d2", "d3"))
    v = cfg["tiers"]
    rates = {}
    paired = []
    for p in data["policies"]:
        rs = p["per_workpiece"]
        ids = [(r["scenario_id"], r["incoming_damage"], r["audit_truth"]) for r in rs]
        if paired:
            assert ids == paired
        paired = ids
        probe_count = np.array([r["probe_count"] for r in rs])
        r_t = np.array([[r["reward"], r["duration"]] for r in rs])
        outcomes = np.array([r["outcome"] for r in rs])
        value_stages = []
        for field, recorded in (
            ("incoming_damage", "incoming_value"),
            ("probe_damage", "probe_value"),
            ("final_damage", "gross"),
        ):
            damage = np.array([r[field] for r in rs])
            val = v["w0"] * np.select(
                [damage < d1, damage < d2, damage < d3], [1, v["v2"], v["v3"]], v["v4"]
            )
            np.testing.assert_allclose(
                val, [r[recorded] for r in rs], rtol=0, atol=1e-14
            )
            value_stages.append(val)
        incoming, before_terminal, gross = value_stages
        probe_loss, terminal_loss = incoming - before_terminal, before_terminal - gross
        np.testing.assert_allclose(
            incoming, probe_loss + terminal_loss + gross, rtol=0, atol=1e-14
        )
        np.testing.assert_allclose(
            r_t[:, 0],
            gross
            - cfg["cost"] * (outcomes == "FAILED")
            - cfg.get("drop_cost", 0) * (outcomes == "DROP"),
            rtol=0,
            atol=1e-14,
        )
        np.testing.assert_allclose(
            r_t[:, 1],
            [cfg["overhead"] + sum(h["seconds"] for h in r["history"]) for r in rs],
            rtol=0,
            atol=1e-12,
        )
        prior = np.asarray(cfg["prior"]["joint"])
        bits = -(prior[prior > 0] * np.log2(prior[prior > 0])).sum()
        seq = p["sequence"]
        if seq is not None:
            for r in rs:
                assert [(h["kind"], h["force"]) for h in r["history"][:-1]] == [
                    (a["kind"], a["force"]) for a in seq
                ]
            sequence = (
                " + ".join(f"{a['kind'].title()} {a['force']:.2f} N" for a in seq)
                or "No probe"
            )
        else:
            sequence = "Observation-dependent"
        rate = r_t.sum(0)
        rate = rate[0] / rate[1]
        np.testing.assert_allclose(rate, p["reward_rate"], rtol=0, atol=1e-13)
        rates[p["name"]] = {
            "id": tag,
            "policy": p["name"],
            "sequence": sequence,
            "n": len(rs),
            "initial_bits": bits,
            "final_bits": np.mean(
                [r["history"][-2]["bits"] if r["probe_count"] else bits for r in rs]
            ),
            "incoming_value": incoming.mean(),
            "probe_loss": probe_loss.mean(),
            "terminal_loss": terminal_loss.mean(),
            "gross": gross.mean(),
            "mean_grasp_N": np.mean([r["history"][-1]["force"] for r in rs]),
            "SUCCESS": (outcomes == "SUCCESS").mean(),
            "FAILED": (outcomes == "FAILED").mean(),
            "DROP": (outcomes == "DROP").mean(),
            "reward": r_t[:, 0].mean(),
            "duration": r_t[:, 1].mean(),
            "rate": rate,
            "probe_count": probe_count.mean(),
            "probe_seconds": np.mean(
                [sum(h["seconds"] for h in r["history"][:-1]) for r in rs]
            ),
            "p_first": (probe_count >= 1).mean(),
            "p_second": (probe_count == 2).mean(),
            "rho": p["rho"],
            "cost": cfg["cost"],
            "drop_cost": cfg.get("drop_cost", 0),
            "extra": cfg["noncontact"],
            "tolerance": d1 / 0.2,
            "tier3": d3,
            "p_incoming_floor": (incoming == v["w0"] * v["v4"]).mean(),
            "floor_value": v["w0"] * v["v4"],
            "calibration_seed": cfg["calibration"]["seed"],
            "evaluation_seed": cfg["evaluation"]["seed"],
            "normal_cells": len(cfg["observation_partitions"]["normal"][0]) + 1,
            "traction_cells": np.prod(
                [len(a) + 1 for a in cfg["observation_partitions"]["traction"]]
            ),
            "pricing_intervals": cfg["intervals"],
            "source": source,
            "reward_time": r_t,
        }
    matrix = np.column_stack([r.pop("reward_time") for r in rates.values()])
    draws = weights(len(paired)) @ matrix
    boot = draws[:, ::2] / draws[:, 1::2]
    adaptive = rates["P4"]["rate"]
    for i, row in enumerate(rates.values()):
        low, high = np.quantile(boot[:, 4] - boot[:, i], [0.025, 0.975])
        row.update(delta=adaptive - row["rate"], lo=low, hi=high)
    return pd.DataFrame(rates.values())


def main(out, archive_root=Path("."), audit_path=None, ledger_paths=None):
    wb112 = archive_root / WB112
    tables = out / "tables"
    folder = out / "sources"
    tables.mkdir(exist_ok=True, parents=True)
    folder.mkdir(exist_ok=True)
    audit = out / "audit"
    audit.mkdir(exist_ok=True)
    evidence_audit = audit if audit_path is None else audit_path
    old = pd.read_csv(wb112 / "metrics.csv").query("policy == 'P4'").set_index("id")
    old_pair = (
        pd.read_csv(wb112 / "contrasts.csv")
        .query("policy == 'P4'")
        .set_index(["id", "against"])
    )
    ledger_rows = []
    provenance = {}
    for tag, meta in old.iterrows():
        ledger_path = None if ledger_paths is None else ledger_paths[tag]
        treatment = read_treatment(tag, meta.source, archive_root, ledger_path)
        for policy, delta, low, high in treatment.loc[
            treatment.policy != "P4", ["policy", "delta", "lo", "hi"]
        ].itertuples(index=False, name=None):
            archived = old_pair.loc[(tag, policy)]
            np.testing.assert_allclose(
                [delta, low, high],
                archived[["delta", "lo", "hi"]].to_numpy(float),
                rtol=0,
                atol=1e-12,
            )
        ledger_rows.append(treatment.assign(population=meta.population, fine=meta.fine))
        used = archive_root / meta.source if ledger_path is None else ledger_path
        provenance[meta.source if ledger_path is None else str(used)] = sha(used)
    data = pd.concat(ledger_rows, ignore_index=True)
    adaptive = data.query("policy == 'P4'").set_index("id")
    immediate = data.query("policy == 'P0'").set_index("id")
    A = data.query("id == 'A3F25' and policy in ['P0', 'P4']")
    assert A.incoming_value.nunique() == 1
    basic = "incoming_value probe_loss terminal_loss gross mean_grasp_N SUCCESS FAILED DROP reward duration rate"
    a_table = A[["policy", "n", *basic.split()]].replace({"policy": POLICIES})
    emit_table(
        tables,
        "T2",
        "Commercial preservation at A3F25",
        a_table,
        a_table.set_index("policy").T.rename_axis("metric").reset_index(),
    )
    t1 = data.query("id == 'A3' and policy in ['P0', 'P1']").set_index("policy")
    t1 = t1[
        [
            "initial_bits",
            "final_bits",
            "SUCCESS",
            "FAILED",
            "DROP",
            "gross",
            "reward",
            "duration",
            "rate",
        ]
    ].T
    t1.columns = [POLICIES[p] for p in t1.columns]
    t1["absolute difference"] = t1.iloc[:, 1] - t1.iloc[:, 0]
    t1["relative difference"] = t1["absolute difference"] / t1.iloc[:, 0].where(
        t1.iloc[:, 0] > 1e-8
    )
    emit_table(
        tables,
        "T1",
        "Nominal mixed-quality economic divergence",
        t1.rename_axis("metric").reset_index(),
    )
    t3 = data.query("id in ['B1F25','B1F25fine','B1F25seed']").copy()
    t3["relative adaptive advantage"] = t3.delta / t3.rate.where(t3.rate > 1e-8)
    t3["policy"] = t3.policy.replace(POLICIES)
    cols = "id policy sequence n probe_count reward duration rate rho delta lo hi"
    emit_table(
        tables,
        "T3",
        "Pristine quarter-tolerance policy comparison",
        t3[[*cols.split(), "relative adaptive advantage"]],
    )
    states = pd.read_csv(evidence_audit / "stopping-workpieces.csv")
    groups = [
        ("Stop", states.query("group == 'Stop'")),
        ("Continue", states.query("group != 'Stop'")),
        ("Compression", states.query("group == 'Compression'")),
        ("Traction", states.query("group == 'Traction'")),
    ]
    variables = [
        key for key in states.select_dtypes("number") if key != "archived_probe_damage"
    ]
    t4 = pd.concat(
        [
            frame[variables]
            .describe()
            .T.rename_axis("metric")
            .reset_index()
            .assign(group=group)
            for group, frame in groups
        ],
        ignore_index=True,
    )
    emit_table(
        tables,
        "T4",
        "Post-first-probe information states",
        t4,
        t4.pivot(index="metric", columns="group", values="mean").reset_index()[
            ["metric", "Stop", "Continue", "Compression", "Traction"]
        ],
        note="Group sizes are "
        + ", ".join(f"{name.lower()} {len(frame)}" for name, frame in groups)
        + ". The CSV includes medians, quartiles and ranges.\n\n",
    )
    candidates = pd.read_csv(evidence_audit / "stopping-candidates.csv")
    diagnostic_terms = [
        "information_value",
        "blind_intervention",
        "direct_probe_time",
        "net",
    ]
    candidate_summary = candidates.groupby(["group", "candidate"])[
        diagnostic_terms
    ].agg(["count", "mean", "median", "min", "max"])
    candidate_summary.columns = ["_".join(col) for col in candidate_summary.columns]
    candidate_summary.to_csv(tables / "diagnostic-by-candidate.csv")
    penalty_ids = [
        tag for tag in adaptive.index if "-f" in tag and not adaptive.loc[tag, "fine"]
    ]
    penalty_ids = list(
        dict.fromkeys(
            [
                "A3",
                "B3",
                "B1F25",
                "A3F25",
                "A3F50",
                "B3F25",
                "B3F50",
                "B3F150",
                *penalty_ids,
            ]
        )
    )
    num = "id population tolerance cost drop_cost n rate rho probe_count p_first p_second p_incoming_floor floor_value"
    t5 = adaptive.loc[penalty_ids].reset_index()[num.split()].copy()
    comparisons = immediate[["rate", "delta", "lo", "hi"]].copy()
    comparisons.columns = ["immediate_rate", "delta", "lo", "hi"]
    t5 = t5.join(comparisons, on="id")
    t5["regime"] = np.select(
        [t5.rate <= 0, t5.probe_count == 0, t5.lo > 0],
        ["Nonpositive rate", "Immediate commitment", "Positive paired interval"],
        "Probing; interval overlaps zero",
    )
    emit_table(
        tables,
        "T5",
        "Reoptimized economic robustness",
        t5,
        t5[
            [
                "id",
                "cost",
                "drop_cost",
                "rate",
                "probe_count",
                "delta",
                "lo",
                "hi",
                "regime",
            ]
        ],
    )
    fine_ids = [
        tag
        for tag in adaptive.index
        if adaptive.loc[tag, "fine"] or tag.endswith("seed")
    ]
    bases = []
    for tag in fine_ids:
        base = tag.removesuffix("-fine").removesuffix("fine").removesuffix("seed")
        assert base in adaptive.index, tag
        bases.append(base)
    t6_ids = list(
        dict.fromkeys(x for pair in zip(bases, fine_ids, strict=True) for x in pair)
    )
    numeric = "id n normal_cells traction_cells pricing_intervals calibration_seed evaluation_seed rho rate probe_count"
    t6 = adaptive.loc[t6_ids].reset_index()[numeric.split()]
    for p, label in [("P0", "immediate"), ("P3", "fixed")]:
        base = data.query("policy == @p").set_index("id")
        t6 = t6.join(
            base[["sequence", "delta", "lo", "hi"]].add_prefix(label + "_"), on="id"
        )
    emit_table(
        tables,
        "T6",
        "Observation partition, calibration and evaluation uncertainty",
        t6,
        t6[
            [
                "id",
                "normal_cells",
                "traction_cells",
                "calibration_seed",
                "probe_count",
                "fixed_delta",
                "fixed_lo",
                "fixed_hi",
            ]
        ],
    )
    meta = {}
    preserved = [
        "retention",
        "noise",
        "failure",
        "drop",
        "common",
        "map",
        "resolution",
        "calibration",
        "diversion",
    ]
    legacy_sources = json.loads((wb112 / "sources/sources.json").read_text())
    for key in preserved:
        key = "physical" if key == "retention" else key
        p = wb112 / "sources" / f"{key}.csv"
        assert sha(p) == legacy_sources[key]["sha256"]
        shutil.copyfile(p, folder / p.name)
        meta[key] = legacy_sources[key]

    def emit(name, frame, origin):
        path = folder / f"{name}.csv"
        assert len(frame)
        frame.to_csv(path, index=False, float_format="%.17g")
        meta[name] = {
            "rows": len(frame),
            "columns": list(frame),
            "sha256": sha(path),
            "from": origin,
        }

    emit("A-preservation", A[["id", "policy", "n", *basic.split()]], A.source.iloc[0])
    tolerance_ids = [
        q + {2: "F25", 4: "F50", 8: "", 12: "F150"}.get(k, f"-l{k}")
        for q in ("B1", "A3", "B3")
        for k in range(2, 13)
    ]
    B = adaptive.loc[tolerance_ids].join(
        immediate[["delta", "lo", "hi"]], rsuffix="_pair"
    )
    emit(
        "B-tolerance",
        B.reset_index()[
            [
                "id",
                "population",
                "n",
                "tolerance",
                "cost",
                "drop_cost",
                "probe_count",
                "p_incoming_floor",
                "floor_value",
                "tier3",
                "delta_pair",
                "lo_pair",
                "hi_pair",
            ]
        ],
        "WB1.11 and WB1.12 paired evaluation ledgers",
    )
    families = {
        "Nominal mixed": ["A1", "A2", "A3"],
        "Sensitive pristine": ["B1F25-low", "B1F25-mid", "B1F25"],
        "Sensitive mixed": ["A3F25-low", "A3F25-mid", "A3F25"],
    }
    C = pd.concat(
        [adaptive.loc[tags].assign(regime=family) for family, tags in families.items()]
    )
    assert C.groupby("regime").initial_bits.apply(list).apply(tuple).nunique() == 1
    C = C.join(immediate[["delta", "lo", "hi"]], rsuffix="_pair")
    emit(
        "C-priors",
        C.reset_index()[
            [
                "id",
                "regime",
                "n",
                "initial_bits",
                "probe_count",
                "probe_seconds",
                "delta_pair",
                "lo_pair",
                "hi_pair",
            ]
        ],
        "WB1.11 and WB1.12 matched mechanical prior sweeps",
    )
    grid = pd.read_csv(evidence_audit / "stopping-grid.csv")
    e_grid = grid.query("extra_seconds == 0")
    empirical = states[["scenario_id", "group", "displacement_mm", "traction_N"]]
    emit(
        "E-stopping",
        pd.concat(
            [empirical.assign(panel="observed"), e_grid.assign(panel="grid")],
            ignore_index=True,
        ),
        "B1F25 observations and diagnostic WB1.11 controller grid; experiments.manuscript_stopping",
    )
    emit("E-signed", e_grid, "B1F25 representative diagnostic grid")
    emit(
        "F-states",
        states[["scenario_id", "group", "entropy", "margin", "net", "force_change"]],
        "Independent B1F25 post-first-probe reconstruction",
    )
    continued = states.query("group != 'Stop'")
    mechanisms = ["commercial", "failed", "drop", "time", "net"]
    waterfall = (
        continued.groupby("group")[mechanisms]
        .mean()
        .assign(n=continued.groupby("group").size())
    )
    emit(
        "G-waterfall",
        waterfall.reset_index(),
        "Selected candidates, independently reconstructed B1F25 planning quantities",
    )
    emit(
        "G-individual",
        continued[["scenario_id", "group", *mechanisms]],
        "Selected candidate decomposition per continued workpiece",
    )
    split = ["information_value", "blind_intervention", "direct_probe_time", "net"]
    emit(
        "information-split",
        states[["scenario_id", "group", *split]],
        "Selected/best candidate B1F25 blind/informed diagnostic",
    )
    H = adaptive.loc[["B1F25", "B1F25-t05", "B1F25-t15", "B1F25-t30"]]
    emit(
        "H-time",
        H.reset_index()[["id", "n", "extra", "p_first", "p_second", "rho"]],
        "WB1.11 and WB1.12 reoptimized B1F25 noncontact-duration treatments",
    )
    emit(
        "H-regions",
        grid,
        "Representative controller grids at the four archived calibrated rates",
    )
    (folder / "sources.json").write_text(json.dumps(meta, indent=2) + "\n")
    (audit / "ledger-hashes.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(
        f"Verified {len(old)} ledgers, {len(data)} policies and {4 * len(old)} archived paired contrasts."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
