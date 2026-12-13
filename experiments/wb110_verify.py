"""Direct paired resampling and action audits, independent of wb110_analysis."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np


def verify(root):
    def table(name, key):
        with (root / name).open() as f:
            return {(r["treatment"], r[key]): r for r in csv.DictReader(f)}

    results = table("summary.csv", "policy")
    contrasts = table("contrasts.csv", "comparator")
    raw = json.loads(Path("configs/wb19b-candidate.json").read_text())
    nominal = json.loads(Path("configs/wb110/nominal.json").read_text())
    assert {k for k in raw.keys() | nominal.keys() if raw.get(k) != nominal.get(k)} == {
        "label"
    }
    draws = np.random.default_rng(1102026).integers(0, 512, (10000, 512))
    errors = []
    anchor = {}
    assert len(results) == 70 and len(contrasts) == 56
    for path in sorted((root / "mac").glob("*/production-experiment.json")):
        name = path.parent.name
        run = json.loads(path.read_text())
        rates = {}
        point = {}
        cfg = run["config"]
        delta = {k for k in raw if k != "label" and cfg[k] != raw[k]}
        expected = set()
        if name.startswith("cost"):
            expected.add("cost")
        if name.startswith("overhead"):
            expected.add("overhead")
        if name == "independent":
            expected.add("prior")
        if name.endswith("fine"):
            expected.add("observation_partitions")
        if "-128-" in name:
            expected.add("calibration")
        assert delta == expected
        for policy in run["policies"]:
            p = policy["name"]
            out = results[name, p]
            records = policy["per_workpiece"]
            assert len(records) == 512
            for i, r in enumerate(records):
                anchor_key = (r["scenario_id"], r["audit_truth"])
                assert anchor.setdefault(i, anchor_key) == anchor_key
            counts = Counter()
            for r in records:
                counts["grade_" + r["grade"]] += 1
                counts["outcome_" + r["outcome"]] += 1
                counts["probe_count_" + str(len(r["history"]) - 1)] += 1
                for a in r["history"][:-1]:
                    counts[f"modality_{a['kind']}"] += 1
                    counts[f"probe_N_{a['kind']}_{a['force']}"] += 1
                last = r["history"][-1]
                if last["kind"] == "GRASP":
                    counts[f"grasp_N_{last['force']}"] += 1
            for key in out:
                if key.startswith(
                    (
                        "grade_",
                        "outcome_",
                        "probe_count_",
                        "modality_",
                        "probe_N_",
                        "grasp_N_",
                    )
                ):
                    assert int(out[key]) == counts[key]
            reward = np.array([r["reward"] for r in records])
            seconds = np.array([r["duration"] for r in records])
            point[p] = reward.sum() / seconds.sum()
            rates[p] = np.concatenate(
                [reward[d].sum(1) / seconds[d].sum(1) for d in np.split(draws, 40)]
            )
            errors.append(abs(point[p] - float(out["rate"])))
            errors.extend(
                abs(
                    np.percentile(rates[p], [2.5, 97.5])
                    - [float(out["lower"]), float(out["upper"])]
                )
            )
        for p, comparator in rates.items():
            if p == "adaptive":
                continue
            c = contrasts[name, p]
            direct = rates["adaptive"] - comparator
            errors.extend(
                abs(
                    np.percentile(direct, [2.5, 97.5])
                    - [float(c["lower"]), float(c["upper"])]
                )
            )
            errors.append(abs((point["adaptive"] - point[p]) - float(c["difference"])))
        print(name, "passed")
    print("Largest absolute point/interval discrepancy", max(errors))
    assert max(errors) < 1e-12


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
