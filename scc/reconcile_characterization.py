"""Read-only reconciliation of WB1.8a4 characterization evidence."""

import argparse
import hashlib
import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


def encode(value):
    return json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def verify_envelope(path):
    envelope = json.loads(path.read_text())
    require(isinstance(envelope, dict), f"Envelope is not an object: {path}")
    require(set(envelope) == {"data", "sha256"}, f"Unexpected envelope fields: {path}")
    actual = hashlib.sha256(encode(envelope["data"])).hexdigest()
    require(actual == envelope["sha256"], f"Corrupt embedded checksum: {path}")
    return envelope["data"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def joint_counts(records):
    counts = defaultdict(Counter)
    for record in records:
        r = record["result"]
        cell = tuple(r["cell"])
        counts[cell][r["outcome"]] += 1
    return counts


def verify_batch(root, batch, expected_valid, expected_invalid, expected_bank):
    folder = root / batch
    valid_paths = sorted(folder.glob("part-*.json"))
    invalid_paths = sorted(folder.glob("invalid-*.json"))
    require(
        (len(valid_paths), len(invalid_paths)) == (expected_valid, expected_invalid),
        f"{batch}: unexpected inventory",
    )

    expected_image = "0d2f09d8042d2acfe02305a07dabbcaf1945365270ed2fd411a171b7c9bed45a"
    manifest = verify_envelope(folder / "manifest.json")
    require(manifest["bank"] == expected_bank, f"{batch}: wrong bank identity")
    require(manifest["count"] == 150, f"{batch}: wrong shard count")
    require(manifest["image"] == expected_image, f"{batch}: wrong image")

    indices = set()
    invalid = {}
    records = []
    task_cells = {}
    scenario_cells = set()

    for path in invalid_paths:
        stem = path.stem
        _, task, index = stem.split("-")
        task, index = int(task), int(index)
        require(task == index % 150 + 1, f"{batch}: invalid task/index mapping")
        require(index not in indices, f"{batch}: duplicate index")
        indices.add(index)
        data = verify_envelope(path)
        require(data["key"]["index"] == index, f"{batch}: invalid-index mismatch")
        require(data["key"]["bank"] == expected_bank, f"{batch}: invalid-bank mismatch")
        require(
            data["key"]["image"] == expected_image, f"{batch}: invalid-image mismatch"
        )
        invalid[index] = data["error"]

    for path in valid_paths:
        stem = path.stem
        _, task, index = stem.split("-")
        task, index = int(task), int(index)
        require(task == index % 150 + 1, f"{batch}: invalid task/index mapping")
        require(index not in indices, f"{batch}: duplicate index")
        indices.add(index)
        data = verify_envelope(path)
        key, r = data["key"], data["result"]
        require(key["index"] == index, f"{batch}: key/index mismatch")
        require(key["count"] == 150, f"{batch}: shard count mismatch")
        require(key["bank"] == expected_bank, f"{batch}: bank mismatch")
        require(key["image"] == expected_image, f"{batch}: image mismatch")
        require(
            tuple(r["cell"]) in task_cells.setdefault(task, {tuple(r["cell"])})
            or task_cells[task] == {tuple(r["cell"])},
            f"{batch}: task/cell mismatch",
        )
        require(
            r["outcome"] in ("SUCCESS", "FAILED", "DROP"),
            f"{batch}: unrecognized outcome",
        )
        require(r["history"] == [], f"{batch}: unexpected probe history")
        require(r["x"] == 0, f"{batch}: nonprincipal precommitment exposure")
        require(
            type(r["diagnostics"]["returned"]) is bool, f"{batch}: invalid return flag"
        )
        require(r["simulated"] in (2.75, 3.75), f"{batch}: invalid simulated duration")
        require(
            r["simulated"] == (3.75 if r["diagnostics"]["returned"] else 2.75),
            f"{batch}: inconsistent simulated duration",
        )
        require("duration" not in r, f"{batch}: local route duration in SCC record")
        for name in ("normal", "work", "simulated"):
            value = r[name]
            require(
                isinstance(value, (int, float)) and math.isfinite(value) and value >= 0,
                f"{batch}: invalid {name}",
            )
        sid = r["scenario"]["scenario_id"]
        require(r["id"] == sid, f"{batch}: scenario/result identity mismatch")
        if (tuple(r["cell"]), sid) in scenario_cells:
            raise ValueError(f"{batch}: duplicate scenario within a cell")
        scenario_cells.add((tuple(r["cell"]), sid))
        records.append({"key": key, "result": r})

    require(indices == set(range(1500)), f"{batch}: incomplete index coverage")
    return {
        "valid": len(valid_paths),
        "invalid": len(invalid_paths),
        "bank": expected_bank,
        "invalid_indices": dict(sorted(invalid.items())),
        "records": records,
        "task_cells": {str(k): sorted(v) for k, v in task_cells.items()},
    }


def verify_repair(root):
    folder = root / "repair"
    parts = sorted(folder.glob("part-*.json"))
    require(len(parts) == 3, "repair: unexpected valid inventory")
    require(not list(folder.glob("invalid-*")), "repair: unexpected invalid record")
    manifest = verify_envelope(folder / "manifest.json")
    require(manifest["count"] == 1, "repair: wrong shard count")
    records = []
    for path in parts:
        data = verify_envelope(path)
        r = data["result"]
        require(
            r["outcome"] in ("SUCCESS", "FAILED", "DROP"),
            "repair: unrecognized outcome",
        )
        records.append({"key": data["key"], "result": r})
    require(len({r["key"]["id"] for r in records}) == 3, "repair: duplicate trial ID")
    return {
        "valid": len(records),
        "invalid": 0,
        "bank": manifest["bank"],
        "records": [
            {
                "index": r["key"]["index"],
                "cell": r["result"]["cell"],
                "outcome": r["result"]["outcome"],
                "normal": r["result"]["normal"],
                "work": r["result"]["work"],
                "simulated": r["result"]["simulated"],
                "scenario_id": r["result"]["scenario"]["scenario_id"],
            }
            for r in records
        ],
    }


def reconcile(root):
    batches = {
        "first10": verify_batch(
            root,
            "first10",
            1492,
            8,
            "85298a9bb9717506c028abaf23e12622b27895c367271f36e70f7547ba97ef30",
        ),
        "next10": verify_batch(
            root,
            "next10",
            1495,
            5,
            "3314d0ff9b2f45de5ee307b35dba06f8e5452400e8aea0cd5dbe840fb9ab2ed7",
        ),
    }
    repair = verify_repair(root)
    original_records = batches["first10"]["records"] + batches["next10"]["records"]
    for batch in batches.values():
        batch.pop("records", None)
        batch.pop("task_cells", None)
    require(len(original_records) == 2987, "unexpected original valid count")
    counts = joint_counts(original_records)
    require(len(counts) == 150, "incomplete Cartesian cell count")
    axes = [sorted({cell[i] for cell in counts}) for i in range(3)]
    require(
        set(counts) == set(itertools.product(*axes)),
        "incomplete Cartesian parameter grid",
    )

    cell_summary = {}
    totals = Counter()
    for cell, outcome_counts in sorted(counts.items()):
        n = sum(outcome_counts.values())
        require(n in (18, 19, 20), f"unexpected original cell coverage: {cell}")
        require(
            sum(outcome_counts.values()) == n,
            f"probability normalization failure: {cell}",
        )
        cell_summary[str(list(cell))] = {
            "N": n,
            "SUCCESS": outcome_counts["SUCCESS"],
            "FAILED": outcome_counts["FAILED"],
            "DROP": outcome_counts["DROP"],
            "p_success": outcome_counts["SUCCESS"] / n,
            "p_failed": outcome_counts["FAILED"] / n,
            "p_drop": outcome_counts["DROP"] / n,
        }
        totals.update(outcome_counts)

    return {
        "original": {
            "valid": len(original_records),
            "invalid": 13,
            "batches": batches,
            "outcomes": dict(totals),
            "cell_summary": cell_summary,
        },
        "repair": repair,
        "assembly": {
            "candidate_artifact_generated": False,
            "reason": "approved route values are absent and repair acceptance/replacement semantics are unresolved",
            "independent_audit": "bernoulli_audit.csv",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = reconcile(args.root)
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
