#!/usr/bin/env python3
"""Independent WB1.8a4 production-bank audit; repair bank excluded.

Usage: python scc/audit_characterization.py /tmp/ek505-wb18a4
Writes bernoulli_audit.csv to the supplied root after structural checks pass.
Does not modify source records or authoritative solver artifacts.
"""

import argparse
import csv
import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

EXPECTED = {"first10": (1492, 8), "next10": (1495, 5)}
EXPECTED_IMAGE = "0d2f09d8042d2acfe02305a07dabbcaf1945365270ed2fd411a171b7c9bed45a"
EXPECTED_BANKS = {
    "first10": "85298a9bb9717506c028abaf23e12622b27895c367271f36e70f7547ba97ef30",
    "next10": "3314d0ff9b2f45de5ee307b35dba06f8e5452400e8aea0cd5dbe840fb9ab2ed7",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def index_from_name(path):
    _prefix, task, index = path.stem.split("-")
    task, index = int(task), int(index)
    require(
        0 <= index < 1500 and task == index % 150 + 1,
        f"Invalid task/index mapping: {path}",
    )
    return index, task


def audit(root):
    cells = defaultdict(Counter)
    task_cells = {}
    scenario_ids = Counter()
    scenario_cells = Counter()
    id_mismatches = []
    key_ids = set()
    batch_cells = defaultdict(Counter)
    invalid_tasks = Counter()
    batch_totals = {}
    for batch, expected in EXPECTED.items():
        valid = sorted((root / batch).glob("part-*.json"))
        invalid = sorted((root / batch).glob("invalid-*.json"))
        print(f"{batch}: {len(valid)} valid, {len(invalid)} invalid")
        require(
            (len(valid), len(invalid)) == expected, f"Unexpected inventory: {batch}"
        )
        indices = set()
        for path in invalid:
            index, task = index_from_name(path)
            require(index not in indices, f"Duplicate index: {path}")
            indices.add(index)
            invalid_tasks[task] += 1
        totals = Counter()
        for path in valid:
            index, task = index_from_name(path)
            require(index not in indices, f"Duplicate index: {path}")
            indices.add(index)
            doc = json.loads(path.read_text())
            data = doc["data"]
            key, r = data["key"], data["result"]
            require(key["index"] == index, f"Key/index mismatch: {path}")
            require(key["count"] == 150, f"Shard count mismatch: {path}")
            require(key["image"] == EXPECTED_IMAGE, f"Image mismatch: {path}")
            require(key["bank"] == EXPECTED_BANKS[batch], f"Bank mismatch: {path}")
            require(key["id"] not in key_ids, f"Duplicate key ID: {path}")
            key_ids.add(key["id"])
            cell = tuple(map(float, r["cell"]))
            require(
                len(cell) == 3 and all(math.isfinite(x) and x > 0 for x in cell),
                f"Bad cell: {path}",
            )
            require(
                task_cells.setdefault(task, cell) == cell, f"Task/cell mismatch: {path}"
            )
            sid = r["scenario"]["scenario_id"]
            require(isinstance(sid, str) and bool(sid), f"Missing scenario ID: {path}")
            require(
                isinstance(r["id"], str) and bool(r["id"]), f"Missing result ID: {path}"
            )
            if sid != r["id"]:
                id_mismatches.append(str(path))
            scenario_ids[sid] += 1
            scenario_cells[(cell, sid)] += 1
            for field in ("normal", "work", "simulated"):
                v = r[field]
                require(
                    isinstance(v, (int, float)) and math.isfinite(v) and v >= 0,
                    f"Bad {field}: {path}",
                )
            require(
                r["simulated"] > 0 and not r["history"], f"Bad duration/history: {path}"
            )
            label = r["outcome"]
            require(
                isinstance(label, str) and bool(label.strip()),
                f"Missing outcome: {path}",
            )
            cells[cell][label] += 1
            totals[label] += 1
            batch_cells[batch][cell] += 1
        require(indices == set(range(1500)), f"Incomplete index coverage: {batch}")
        batch_totals[batch] = totals
    require(
        len(cells) == len(task_cells) == len(set(task_cells.values())) == 150,
        "Expected 150 distinct task/cell pairs",
    )
    require(sum(scenario_ids.values()) == 2987, "Unexpected valid trial count")
    print("Distinct scenario IDs:", len(scenario_ids))
    print("Repeated scenario IDs:", sum(n > 1 for n in scenario_ids.values()))
    repeated_within = [
        (cell, sid, n) for (cell, sid), n in scenario_cells.items() if n > 1
    ]
    print("Repeated scenario IDs within a cell:", len(repeated_within))
    for item in repeated_within[:20]:
        print("  REPEATED WITHIN CELL:", item)
    print("Scenario/result ID mismatches:", len(id_mismatches))
    for item in id_mismatches[:20]:
        print("  ID MISMATCH:", item)
    if repeated_within or id_mismatches:
        print(
            "WARNING: identity semantics need reconciliation before production release."
        )
    axes = [sorted({c[i] for c in cells}) for i in range(3)]
    require(
        set(cells) == set(itertools.product(*axes)),
        "Incomplete Cartesian parameter grid",
    )
    for task, cell in task_cells.items():
        n = sum(cells[cell].values())
        require(n == 20 - invalid_tasks[task], f"Unexpected coverage: {cell}")
        require(
            all(0 < batch_cells[b][cell] <= 10 for b in EXPECTED),
            f"Unexpected batch coverage: {cell}",
        )
    totals = sum(cells.values(), Counter())
    labels = sorted(totals)
    print("\nParameter axes (k, mu, force):", axes)
    print("Batch outcomes:", {b: dict(t) for b, t in batch_totals.items()})
    print("Overall outcomes:", dict(totals))
    print(
        "Cell coverage:",
        dict(sorted(Counter(sum(c.values()) for c in cells.values()).items())),
    )
    print("\nBernoulli parameters (SUCCESS versus all other valid outcomes):")
    dest = root / "bernoulli_audit.csv"
    with dest.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["k", "mu", "force", "n_valid", *labels, "p_success", "p_failure"]
        )
        for cell, counts in sorted(cells.items()):
            n = sum(counts.values())
            ps = counts["SUCCESS"] / n
            writer.writerow(
                [
                    *cell,
                    n,
                    *(counts[x] for x in labels),
                    ps,
                    (n - counts["SUCCESS"]) / n,
                ]
            )
            print(
                f"k={cell[0]:7g} mu={cell[1]:.3f} F={cell[2]:5.2f} n={n:2d} pS={ps:.4f} {dict(counts)}"
            )
    print(f"\nOverall success fraction: {totals['SUCCESS'] / 2987:.6f}")
    print(f"CSV: {dest}")
    print("ALL HARD STRUCTURAL CHECKS PASSED (review identity diagnostics above)")
    print(
        "LIMITATIONS: repair records excluded; embedded checksums, approved manifests, outcome vocabulary/classification and physical plausibility not independently verified."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    audit(args.root)


if __name__ == "__main__":
    main()
