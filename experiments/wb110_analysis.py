"""Matched bootstrap, endpoint summaries and treatment audits. No policy imports."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from wb110_runs import plans

SEED = 1102026
N = 512
B = 10000
ORDER = ("terminal", "fixed-normal", "fixed-traction", "fixed-both", "adaptive")


def save(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def limits(values):
    return np.quantile(values, [0.025, 0.975], method="linear")


def bootstrap_weights():
    rng = np.random.Generator(np.random.PCG64(SEED))
    indices = rng.integers(N, size=(B, N))
    return np.array([np.bincount(x, minlength=N) for x in indices], dtype=float)


def analyze(root):
    weights = bootstrap_weights()
    summary = []
    contrasts = []
    frequencies = []
    sensitivity = []
    dependence = []
    ref_rates = {}
    matched = {}
    base = None
    chosen = {}
    for treatment, cfg in plans():
        result = json.loads(
            (root / "mac" / treatment / "production-experiment.json").read_text()
        )
        assert (
            result["config"]
            == cfg
            == json.loads(Path("configs/wb110", treatment + ".json").read_text())
        )
        assert cfg["evaluation"] == {"count": 512, "seed": 19132, "synthetic": False}
        assert tuple(p["name"] for p in result["policies"]) == ORDER
        rates = {}
        est = {}
        for p in result["policies"]:
            name = p["name"]
            tag = {"treatment": treatment, "policy": name}
            rows = p["per_workpiece"]
            ids = [r["scenario_id"] for r in rows]
            if base is None:
                base = ids
            assert ids == base and len(ids) == len(set(ids)) == N
            for i, r in enumerate(rows):
                pair = (r["scenario"], r["audit_truth"])
                assert matched.setdefault(i, pair) == pair
                key = (cfg["prior"]["r"], i)
                assert (
                    matched.setdefault(key, r["incoming_damage"])
                    == r["incoming_damage"]
                )
            y = np.array([[r["reward"], r["duration"]] for r in rows])
            total = y.sum(0)
            draws = weights @ y
            rates[name] = draws[:, 0] / draws[:, 1]
            est[name] = total[0] / total[1]
            assert (
                abs(est[name] - p["reward_rate"]) < 1e-12
                and abs(p["rho_residual"]) < 1e-10
            )
            lo, hi = limits(rates[name])
            stats = {
                **tag,
                "n": N,
                "rho": p["rho"],
                "root_residual": p["rho_residual"],
                "total_reward": p["total_reward"],
                "seconds": p["total_duration"],
                "rate": p["reward_rate"],
                "lower": lo,
                "upper": hi,
                "mean_reward": p["mean_reward"],
                "mean_seconds": p["mean_duration"],
                "throughput": p["physical_throughput"],
                "probes": p["probe_count_total"],
                "probe_seconds": p["total_probe_seconds"],
                "negative_rewards": int(sum(y[:, 0] < 0)),
                "calibration_s": p["calibration_seconds"],
                "evaluation_s": p["runtime_seconds"],
                "eval_ms": 1000 * p["evaluation_seconds_per_item"],
                "whole_run_s": result["elapsed_seconds"],
            }
            for k in (
                "incoming_damage",
                "final_damage",
                "normal_exposure",
                "abrasion_exposure",
            ):
                vals = np.array([r[k] for r in rows])
                for suffix, v in zip(
                    ("mean", "sd", "min", "median", "max"),
                    (
                        vals.mean(),
                        vals.std(ddof=1),
                        vals.min(),
                        np.median(vals),
                        vals.max(),
                    ),
                    strict=True,
                ):
                    stats[k + "_" + suffix] = v
            # Cumulative exposure includes the sampled terminal increments.
            # Subtract them before computing the irreversible probe-only change.
            probe_exposures = np.array(
                [[r["normal_exposure"], r["abrasion_exposure"]] for r in rows]
            ) - np.array([r["terminal_increments"] for r in rows])
            assert np.all(probe_exposures >= 0)
            hazard = probe_exposures @ np.array(
                [cfg["mechanics"]["beta"], cfg["mechanics"]["eta"]]
            )
            stats["probe_damage_increment_mean"] = np.mean(
                -np.expm1(-hazard)
                * (1 - np.array([r["incoming_damage"] for r in rows]))
            )
            divisions = {
                "outcome": (p["outcomes"], N),
                "grade": (p["commercial_grade_counts"], N),
                "probe_count": (
                    {
                        str(j): sum(r["probe_count"] == j for r in rows)
                        for j in range(3)
                    },
                    N,
                ),
                "modality": (p["probe_modalities"], p["probe_count_total"]),
                "grasp_N": (p["grasp_force_counts"], N - p["outcomes"]["DIVERT"]),
            }
            probes = Counter(
                (a["kind"], a["force"]) for r in rows for a in r["history"][:-1]
            )
            divisions["probe_N"] = (
                {
                    f"{kind.upper()}_{force}": probes[kind.upper(), force]
                    for kind, forces in cfg["probe_forces"].items()
                    for force in forces
                },
                p["probe_count_total"],
            )
            for group, (counts, denom) in divisions.items():
                assert sum(counts.values()) == denom
                for category, num in counts.items():
                    stats[f"{group}_{category}"] = num
                    frequencies.append(
                        {
                            **tag,
                            "group": group,
                            "category": category,
                            "count": num,
                            "denominator": denom,
                            "share": num / denom if denom else "",
                            "per_workpiece": num / N,
                        }
                    )
            summary.append(stats)
            if treatment == "nominal":
                ref_rates[name] = rates[name]
            if treatment == "independent":
                before, original = chosen["nominal", name]
                lower, upper = limits(rates[name] - ref_rates[name])
                dependence.append(
                    {
                        **tag,
                        "difference_vs_nominal": est[name] - original["rate"],
                        "lower": lower,
                        "upper": upper,
                        "changed_actions": sum(
                            u["actions"] != v["actions"]
                            for u, v in zip(before, rows, strict=True)
                        ),
                    }
                )
            key = (treatment.split("-")[0], name)
            old = chosen.setdefault(key, (rows, stats))
            if "-" in treatment:
                a, prior = old
                sensitivity.append(
                    {
                        **tag,
                        "rho_delta": p["rho"] - prior["rho"],
                        "rho_pct": 100 * (p["rho"] / prior["rho"] - 1),
                        "rate_delta": p["reward_rate"] - prior["rate"],
                        "changed_sequences": sum(
                            u["actions"] != v["actions"]
                            for u, v in zip(a, rows, strict=True)
                        ),
                        "changed_probes": sum(
                            u["actions"][:-1] != v["actions"][:-1]
                            for u, v in zip(a, rows, strict=True)
                        ),
                        "changed_terminal": sum(
                            u["actions"][-1] != v["actions"][-1]
                            for u, v in zip(a, rows, strict=True)
                        ),
                        "changed_outcomes": sum(
                            u["outcome"] != v["outcome"]
                            for u, v in zip(a, rows, strict=True)
                        ),
                    }
                )
        for comparator in ORDER[:-1]:
            diff = rates["adaptive"] - rates[comparator]
            lower, upper = limits(diff)
            contrasts.append(
                {
                    "treatment": treatment,
                    "comparator": comparator,
                    "difference": est["adaptive"] - est[comparator],
                    "lower": lower,
                    "upper": upper,
                    "bootstrap_sd": diff.std(ddof=1),
                }
            )
        print(treatment, *(round(est[n], 6) for n in ORDER))
    assert any(matched[(-0.6, i)] != matched[(0, i)] for i in range(N))
    for stem, table in (
        ("summary", summary),
        ("dependence", dependence),
        ("contrasts", contrasts),
        ("frequencies", frequencies),
        ("sensitivity", sensitivity),
    ):
        save(root / (stem + ".csv"), table)


if __name__ == "__main__":
    analyze(Path(sys.argv[1]))
