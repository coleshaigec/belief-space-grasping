"""Compact plot sources derived only from measured ledgers and verified summaries."""

import hashlib
import json
from pathlib import Path

import pandas as pd


def prepare(root):
    folder = root / "sources"
    folder.mkdir(exist_ok=True)
    summary = pd.read_csv(root / "metrics.csv")
    comparisons = pd.read_csv(root / "contrasts.csv")
    m = summary[summary.policy == "P4"].set_index("id", drop=False)
    gain = comparisons[
        (comparisons.policy == "P4") & (comparisons.against == "P0")
    ].set_index("id", drop=False)
    extra = comparisons[
        (comparisons.policy == "P4") & (comparisons.against == "P3")
    ].set_index("id", drop=False)
    sources = {}

    def emit(name, frame, keys, source="metrics.csv"):
        file = folder / (name + ".csv")
        df = frame[keys.split()]
        if df.empty or df.isna().any().any():
            raise ValueError(name)
        df.to_csv(file, index=False)
        sources[name] = {
            "rows": len(frame),
            "columns": list(df.columns),
            "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
            "from": source,
            "conditions": list(frame.id.unique()) if "id" in frame else [],
        }

    def series(frame, names, suffixes):
        cases = [q for q in names for _ in suffixes]
        return frame.loc[[q + suffix for q in names for suffix in suffixes]].assign(
            case=cases
        )

    ids = []
    for q in ["B1", "A3", "B3"]:
        for k in range(2, 13):
            ids.append(
                q + {2: "F25", 4: "F50", 8: "", 12: "F150"}.get(k, "-l" + str(k))
            )
    emit("tolerance", m.loc[ids], "id population tolerance probe_count probe_loss")
    ci = "policy against delta lo hi"
    emit(
        "advantage",
        pd.concat([gain.loc[ids], extra.loc[ids]]),
        "id population tolerance " + ci,
        "contrasts.csv",
    )
    penalty = ["A3", "B3", "A3F25", "B1F25", "A3F50"]
    emit(
        "failure",
        series(gain, penalty, ["-f0", "-f25", ""]),
        "id case cost " + ci,
        "contrasts.csv",
    )
    emit(
        "drop",
        series(gain, ["B3", "B1F25", "A3F25"], ["", "-f50d25", "-f50d50"]),
        "id case drop_cost " + ci,
        "contrasts.csv",
    )
    cases = ["B3", "A3F25", "B1F25", "A3F50", "B3-f50d50"]
    emit(
        "components",
        gain.loc[cases].assign(case=["B3", "A3F25", "B1F25", "A3F50", "B3 + drop"]),
        "id case commercial failed drop time delta",
        "contrasts.csv",
    )
    for name, suffixes, axis in [
        ("extra", ["", "-t05", "-t15", "-t30"], "extra"),
        ("common", ["-h05", "", "-h12"], "overhead"),
        ("prior", ["-low", "-mid", ""], "sd_k sd_mu"),
        ("noise", ["-s05", "", "-s20"], "sigma"),
    ]:
        labels = ["B1F25", "A3F25"]
        f = series(m, labels, suffixes)
        for key in ci.split():
            f[key] = gain.loc[f.index, key]
        emit(
            name,
            f,
            "id case probe_count " + axis + " " + ci,
            "metrics.csv + contrasts.csv",
        )
    q = comparisons[
        (comparisons.policy == "P1") & (comparisons.against == "P0")
    ].set_index("id", drop=False)
    ids = ["A3", "B3", "A3F25", "B1F25", "A1", "A5"]
    emit(
        "information",
        q.loc[ids].assign(case=ids),
        "id case entropy " + ci,
        "contrasts.csv",
    )
    h = pd.read_csv(root / "history.csv")
    h["delta"] = h.id.map(extra.delta)
    for tag in ["B1F25", "B1F25fine"]:
        emit(
            tag,
            h[h.id == tag],
            "id scenario_id first force second delta",
            "history.csv + contrasts.csv",
        )
    g = pd.read_csv("outputs/wb111/regimes.csv")
    emit(
        "map",
        g[(g["map"] == "C") & (g.stage == "coordinates")],
        "id x y probe probe_count info adapt",
        "WB1.11 map C, coordinates.json and maps",
    )
    transport = json.loads(
        Path("outputs/wb18b/characterization/transport.json").read_text()
    )
    sha = hashlib.sha256(
        json.dumps(transport, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert sha == "11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4"
    physical = pd.DataFrame(
        [
            {
                "k": a["cell"][0],
                "mu": a["cell"][1],
                "force": a["cell"][2],
                "n": a["N"],
                **{z: a[z] / a["N"] for z in ["SUCCESS", "FAILED", "DROP"]},
            }
            for a in transport["counts"]
        ]
    )
    assert physical.n.sum() == 2987 and len(physical) == 150
    emit(
        "physical",
        physical,
        "k mu force n SUCCESS FAILED DROP",
        "WB1.8b valid original kernel " + sha,
    )
    selected = physical.loc[
        (physical.k == 1000)
        & (physical.mu.isin([0.2, 0.6]))
        & physical.force.isin([0.5, 1, 2])
    ].sort_values(["mu", "force"])
    emit(
        "composition",
        selected.assign(
            case=[
                f"{a:g} N\nμ={b:g}"
                for a, b in zip(selected["force"], selected["mu"], strict=True)
            ]
        ),
        "case k mu force n SUCCESS FAILED DROP",
        "WB1.8b at 1000 N/m " + sha,
    )
    emit(
        "grades",
        m.loc[cases].assign(case=cases),
        "id case gradeI gradeII gradeIII gradeIV SUCCESS FAILED DROP",
    )
    for name, labels, suffixes, settings in [
        (
            "resolution",
            ["B1F25", "A3F50", "B3", "edge"],
            ["", "fine"],
            ["Default", "Refined"],
        ),
        (
            "calibration",
            ["B1F25", "edge"],
            ["fine", "seed"],
            ["Seed 111031", "Seed 111091"],
        ),
    ]:
        f = series(m, labels, suffixes)
        emit(
            name,
            f.assign(setting=settings * len(labels)),
            "id case setting calibrated rate",
        )
    div = []
    for tag, cost in [("cost15", 0.15), ("nominal", 0.5), ("cost80", 0.8)]:
        run = json.loads(
            Path("outputs/wb110/mac", tag, "production-experiment.json").read_text()
        )
        assert run["config"]["cost"] == cost
        for p in run["policies"]:
            if p["name"] in ("adaptive", "terminal"):
                rs = p["per_workpiece"]
                div.append(
                    {
                        "id": tag,
                        "cost": cost,
                        "policy": p["name"],
                        "rate": sum(x["reward"] for x in rs)
                        / sum(x["duration"] for x in rs),
                    }
                )
    emit(
        "diversion",
        pd.DataFrame(div),
        "id cost policy rate",
        "WB1.10 unrestricted ledgers",
    )
    (folder / "sources.json").write_text(json.dumps(sources, indent=2))


if __name__ == "__main__":
    prepare(Path("outputs/wb112"))
