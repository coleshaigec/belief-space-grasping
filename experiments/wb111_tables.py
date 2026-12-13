"""Manuscript tables and post hoc, audit-only threshold and decision diagnostics."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

root = Path(sys.argv[1])


def rows(name):
    with (root / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


data = {(r["id"], r["policy"]): r for r in rows("summary")}
tables = []
bins = []
for tag, j in data:
    if j != "P4":
        continue
    group = data[tag, j]["group"]
    if group not in ("main", "resolution"):
        continue
    ps = [data[tag, "P" + str(i)] for i in range(5)]
    a = ps[-1]
    tables.append(
        "| "
        + " | ".join(
            [
                tag,
                *[p["sequence"] for p in ps[1:4]],
                *[format(float(p["rate"]), ".6f") for p in ps],
                format(float(a["calibrated"]), ".6f"),
                str(round(512 * float(a["p2"]))),
            ]
        )
        + " |"
    )
    report = json.loads((root / group / tag / "production-experiment.json").read_text())
    tiers = report["config"]["tiers"]
    groups = defaultdict(list)
    for r in report["policies"][4]["per_workpiece"]:
        gap = min(
            [
                tiers[k] - r["incoming_damage"]
                for k in ("d1", "d2", "d3")
                if tiers[k] > r["incoming_damage"]
            ],
            default=None,
        )
        groups[
            "floor" if gap is None else "within .02" if gap <= 0.02 else "farther"
        ].append(r)
        if r["probe_count"]:
            groups[
                "continued" if r["probe_count"] == 2 else "stopped after one"
            ].append(r)
    for label, subset in groups.items():

        def mean(fn, subset=subset):
            return sum(fn(x) for x in subset) / len(subset)

        bins.append(
            [
                tag,
                label,
                len(subset),
                mean(lambda x: x["incoming_value"] - x["probe_value"]),
                mean(lambda x: x["probe_value"] - x["gross"]),
                mean(lambda x: x["history"][-1]["force"]),
                mean(
                    lambda x, report=report: x["history"][0].get(
                        "bits", float(report["prior"]["bits"])
                    )
                ),
                mean(lambda x: x["final_damage"]),
            ]
        )
with (root / "diagnostics.csv").open("w") as f:
    out = csv.writer(f)
    out.writerow(
        [
            "id",
            "group",
            "n",
            "probe_loss",
            "terminal_loss",
            "grasp_N",
            "bits_at_first_decision_after_probe_or_prior",
            "final_damage",
        ]
    )
    out.writerows(bins)
(root / "rates.md").write_text(
    """# Grasp-required economic rates

Normalized value per modeled second. P0 through P4 are evaluation ratios. The last two columns give the adaptive calibration root and number receiving a second probe out of 512. N and T suffixes are hundredths of a newton per jaw. Fine, seed, edge and target rows are diagnostic only.

|Condition|P1 choice|P2 choice|P3 choice|P0|P1|P2|P3|P4|P4 root|Two|
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
"""
    + "\n".join(tables)
    + "\n"
)
# Repeated numerical points in separate grids must agree even if serialized
# int and float literals produced distinct run labels.
reps = []
for f in sorted((root / "maps").glob("*/production-experiment.json")):
    d = json.loads(f.read_text())
    cfg = d["config"]
    del cfg["label"]
    for prior, file in reps:
        if prior == cfg:
            other = json.loads(file.read_text())
            for p, q in zip(d["policies"], other["policies"], strict=True):
                assert p["per_workpiece"] == q["per_workpiece"] and p["rho"] == q["rho"]
            print("shared setting", file.parent.name, f.parent.name)
            break
    else:
        reps.append((cfg, f))
print("unique coarse configurations", len(reps))
