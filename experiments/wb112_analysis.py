"""Run with python -m experiments.wb112_analysis from the repository root."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.manuscript_data import (
    aggregate_policy_metrics,
    calculate_economic_decomposition,
    calculate_paired_reward_rate_difference,
)
from experiments.wb111_analysis import sequence, summarize, weights

root = Path("outputs/wb112")
old = Path("outputs/wb111")


def ledgers():
    for folder in (old / "main", old / "resolution", root / "runs"):
        for p in sorted(folder.glob("*/production-experiment.json")):
            if p.parent.name != "integration":
                yield p


def main():
    rows = []
    contrasts = []
    inventory = []
    transitions = []
    hist = []
    for path in ledgers():
        tag = path.parent.name
        data = json.loads(path.read_text())
        c = data["config"]
        assert (
            c["evaluation"]["count"] == 512
            and c["calibration"]["count"] == 128
            and c["grasp_required"]
        )
        dmg = c["prior"]["damage"]
        base = {
            "id": tag,
            "source": str(path),
            "wall_s": data["elapsed_seconds"],
            "cost": c["cost"],
            "drop_cost": c.get("drop_cost", 0),
            "tolerance": round(c["tiers"]["d1"] / 0.2, 5),
            "extra": c["noncontact"],
            "overhead": c["overhead"],
            "sd_k": np.sqrt(data["prior"]["k_variance"]),
            "sd_mu": np.sqrt(data["prior"]["mu_variance"]),
            "sigma": np.sqrt(c["normal"]["covariance"][0][0] / 4e-8),
            "population": {
                (0, 0.2): "Pristine",
                (0, 0.4): "Mixed",
                (0.2, 0.6): "Damaged",
            }.get((dmg["low"], dmg["high"]), "Diagnostic"),
            "fine": len(c["observation_partitions"]["normal"][0]) > 4,
            "seed": c["calibration"]["seed"],
        }
        for q in data["inventory"]:
            inventory.append({"id": tag, **q, "sequence": sequence(q["sequence"])})
        ps = data["policies"]
        metrics = []
        for p in ps:
            rs = p["per_workpiece"]
            row = summarize(p, base, data["prior"], transitions)
            result = aggregate_policy_metrics(rs, c["cost"], base["drop_cost"])
            for k in result.keys() & row.keys():
                assert abs(result[k] - row[k]) < 1e-11
            row.update(result)
            rows.append(row)
            metrics.append(row)
            if tag in ("B1F25", "B1F25fine") and p["name"] == "P4":
                for rec in rs:
                    a = rec["history"][:-1]
                    hist.append(
                        {
                            "id": tag,
                            "scenario_id": rec["scenario_id"],
                            "first": a[0]["kind"],
                            "force": a[0]["force"],
                            "second": a[1]["kind"] if len(a) > 1 else "STOP",
                        }
                    )
        for a, b in [(4, 0), (4, 1), (4, 2), (4, 3), (1, 0)]:
            pair = calculate_paired_reward_rate_difference(
                ps[a]["per_workpiece"], ps[b]["per_workpiece"], weights(512)
            )
            v, u = metrics[a], metrics[b]
            contrasts.append(
                {
                    **base,
                    "policy": v["policy"],
                    "against": u["policy"],
                    **pair,
                    **calculate_economic_decomposition(v, u),
                    "gross_delta": v["gross_rate"] - u["gross_rate"],
                    "failed_saved": u["failed_rate"] - v["failed_rate"],
                    "drop_saved": u["drop_rate"] - v["drop_rate"],
                    "entropy": v["realized_gain"],
                    "best": metrics[3]["sequence"],
                }
            )
    for f, items in [
        ("metrics", rows),
        ("contrasts", contrasts),
        ("inventory", inventory),
        ("transitions", transitions),
        ("history", hist),
    ]:
        pd.DataFrame(items).to_csv(root / (f + ".csv"), index=False)
        print(f, len(items))


if __name__ == "__main__":
    main()
