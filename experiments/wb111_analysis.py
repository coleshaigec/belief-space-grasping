"""Ledger summaries and matched ratio bootstrap, including common-stream contrasts."""

import json
import sys
from collections import Counter
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd


@cache
def weights(n):
    rng = np.random.default_rng(1112026)
    return np.array(
        [np.bincount(rng.integers(n, size=n), minlength=n) for _ in range(10000)], float
    )


def command(a):
    return a["kind"][0] + str(round(100 * a["force"]))


def sequence(q):
    return "adaptive" if q is None else "+".join(map(command, q)) or "commit"


def summarize(p, base, prior, transitions):
    r = p["per_workpiece"]
    n = len(r)
    probes = [h for x in r for h in x["history"][:-1]]

    def avg(key):
        return sum(x[key] for x in r) / n

    def freq(key, val):
        return sum(x[key] == val for x in r) / n

    vals = {
        key: avg(key)
        for key in (
            "incoming_damage",
            "probe_damage",
            "final_damage",
            "incoming_value",
            "probe_value",
            "gross",
            "expected_incoming",
            "expected_postprobe",
            "normal_exposure",
            "abrasion_exposure",
            "probe_count",
            "reward",
            "duration",
        )
    }
    row = {
        **base,
        "policy": p["name"],
        "n": n,
        "sequence": sequence(p["sequence"]),
        "calibrated": p["rho"],
        "residual": p["rho_residual"],
        "rate": p["reward_rate"],
        "calibration_s": p["seconds"],
        "evaluation_s": p["runtime_seconds"],
        **vals,
    }
    row.update(
        total_time=n * vals["duration"],
        total_reward=n * vals["reward"],
        throughput=1 / vals["duration"],
        probe_loss=avg("incoming_value") - avg("probe_value"),
        terminal_loss=avg("probe_value") - avg("gross"),
        probe_delta=avg("probe_damage") - avg("incoming_damage"),
        terminal_delta=avg("final_damage") - avg("probe_damage"),
        downgrade=sum(x["grade"] != x["incoming_grade"] for x in r) / n,
        unchanged=sum(x["grade"] == x["incoming_grade"] for x in r) / n,
    )
    for k in range(3):
        row[f"p{k}"] = freq("probe_count", k)
    for k in ("SUCCESS", "FAILED", "DROP"):
        row[k] = freq("outcome", k)
    for key in ["incoming_grade", "probe_grade", "grade"]:
        for g in ["I", "II", "III", "IV"]:
            row[key + g] = freq(key, g)
    for before, after in [
        ("incoming_grade", "probe_grade"),
        ("probe_grade", "grade"),
        ("incoming_grade", "grade"),
    ]:
        totals = Counter(x[before] for x in r)
        for (g, h), count in Counter((x[before], x[after]) for x in r).items():
            transitions.append(
                {
                    **base,
                    "policy": p["name"],
                    "from_stage": before,
                    "to_stage": after,
                    "source": g,
                    "target": h,
                    "count": count,
                    "joint": count / n,
                    "conditional": count / totals[g],
                }
            )
    for k in ["N35", "N70", "T20", "T35"]:
        row[k] = sum(command(h) == k for h in probes) / n
        row["first" + k] = (
            sum(x["probe_count"] > 0 and command(x["history"][0]) == k for x in r) / n
        )
    for f in [0.5, 0.75, 1, 1.25, 1.5, 2]:
        row[f"G{round(f * 100)}"] = sum(x["history"][-1]["force"] == f for x in r) / n
    for a, k in enumerate(["normal", "abrasion"]):
        row[k + "_terminal"] = sum(x["terminal_increments"][a] for x in r) / n
        row[k + "_probe"] = avg(k + "_exposure") - row[k + "_terminal"]
    row["expected_gain"] = sum(a["expected_gain"] for a in probes) / n
    for step in range(2):
        chosen = [x for x in r if x["probe_count"] > step]
        if chosen:
            row[f"expected_gain{step + 1}"] = sum(
                x["history"][step]["expected_gain"] for x in chosen
            ) / len(chosen)
            row[f"gain{step + 1}"] = sum(
                (prior["bits"] if step == 0 else x["history"][0]["bits"])
                - x["history"][step]["bits"]
                for x in chosen
            ) / len(chosen)
    row["mean_grasp"] = sum(x["history"][-1]["force"] for x in r) / n
    for k, v in prior.items():
        row["prior_" + k] = v
        row["final_" + k] = (
            sum(x["history"][-2][k] if x["probe_count"] else v for x in r) / n
        )
        for j in range(2):
            vals2 = [x["history"][j][k] for x in r if x["probe_count"] > j]
            if vals2:
                row[f"after{j + 1}_" + k] = sum(vals2) / len(vals2)
    row["realized_gain"] = prior["bits"] - row["final_bits"]
    return row


def ci(v):
    return np.quantile(v, [0.025, 0.975])


def main(root):
    tables = []
    transitions = []
    contrasts = []
    inventory = []
    sensitivity = []
    actions = {}
    samples = {}
    points = {}
    for group in ["main", "resolution", "maps", "edges"]:
        for path in sorted((root / group).glob("*/production-experiment.json")):
            tag = path.parent.name
            if tag == "integration":
                continue
            d = json.loads(path.read_text())
            base = {"group": group, "id": tag, "wall_s": d["elapsed_seconds"]}
            for q in d["inventory"]:
                inventory.append({**base, **q, "sequence": sequence(q["sequence"])})
            ps = d["policies"]
            rows = [summarize(p, base, d["prior"], transitions) for p in ps]
            values = np.array(
                [[[r["reward"], r["duration"]] for r in p["per_workpiece"]] for p in ps]
            )
            totals = weights(values.shape[1]) @ values.transpose(1, 0, 2).reshape(
                values.shape[1], 10
            )
            rates = totals[:, ::2] / totals[:, 1::2]
            if group in ["main", "resolution"]:
                samples[tag] = rates
                actions[tag] = [
                    [
                        tuple((a["kind"], a["force"]) for a in r["history"])
                        for r in p["per_workpiece"]
                    ]
                    for p in ps
                ]
            for j, row in enumerate(rows):
                row["lo"], row["hi"] = ci(rates[:, j])
                if j == 4:
                    continue
                delta = rows[4]["rate"] - row["rate"]
                lo, hi = ci(rates[:, 4] - rates[:, j])
                contrasts.append(
                    {
                        **base,
                        "against": row["policy"],
                        "delta": delta,
                        "relative": delta / row["rate"] if row["rate"] else None,
                        "lo": lo,
                        "hi": hi,
                        **{
                            k: rows[4][k] - row[k]
                            for k in (
                                "reward",
                                "duration",
                                "throughput",
                                "SUCCESS",
                                "FAILED",
                                "DROP",
                                "gradeI",
                                "gradeII",
                                "gradeIII",
                                "gradeIV",
                            )
                        },
                    }
                )
            tables.extend(rows)
            points[tag] = {
                **rows[4],
                "info": rows[4]["calibrated"] - rows[0]["calibrated"],
                "adapt": rows[4]["calibrated"] - rows[3]["calibrated"],
                "fixed": rows[3]["sequence"],
                "probe": 1 - rows[4]["p0"],
            }
    for name in actions:
        if not name.endswith(("fine", "seed")):
            continue
        orig = name[:-4]
        for j in range(5):
            old, new = actions[orig][j], actions[name][j]
            sensitivity.append(
                {
                    "id": name,
                    "base": orig,
                    "policy": f"P{j}",
                    "changed": sum(a != b for a, b in zip(old, new, strict=True)),
                    "grasp_changed": sum(
                        a[-1] != b[-1] for a, b in zip(old, new, strict=True)
                    ),
                    "length_changed": sum(
                        len(a) != len(b) for a, b in zip(old, new, strict=True)
                    ),
                }
            )
    effects = []
    for name, v in samples.items():
        for j in (0, 3):
            lo, hi = ci(v[:, 4] - v[:, j] - samples["A3"][:, 4] + samples["A3"][:, j])
            effects.append(
                {
                    "id": name,
                    "against": f"P{j}",
                    "lo": lo,
                    "hi": hi,
                    "delta": next(
                        x["delta"]
                        for x in contrasts
                        if x["id"] == name and x["against"] == f"P{j}"
                    )
                    - next(
                        x["delta"]
                        for x in contrasts
                        if x["id"] == "A3" and x["against"] == f"P{j}"
                    ),
                }
            )
    geo = []
    for file in ["coordinates", "midpoints"]:
        for m, x, y, tag in json.loads(Path(f"configs/wb111/{file}.json").read_text()):
            geo.append({"map": m, "stage": file, "x": x, "y": y, **points[tag]})
    for filename, data in [
        ("summary", tables),
        ("transitions", transitions),
        ("contrasts", contrasts),
        ("inventory", inventory),
        ("regimes", geo),
        ("sensitivity", sensitivity),
        ("coupled", effects),
    ]:
        pd.DataFrame(data).to_csv(root / (filename + ".csv"), index=False)
        print(filename, len(data))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
