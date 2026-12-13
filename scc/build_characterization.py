"""Build reconciliation-aware population-joint-v1-r1 evidence from WB1.8a4."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from runpy import run_path

from adaptive_grasping.characterization import Grid
from adaptive_grasping.delivery import Routes
from adaptive_grasping.economics import Outcome
from adaptive_grasping.scenarios import Population, identity
from adaptive_grasping.transport import Transport


def encode(value):
    return json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def envelope(path):
    doc = json.loads(path.read_text())
    require(set(doc) == {"data", "sha256"}, f"Unexpected envelope fields: {path}")
    require(
        hashlib.sha256(encode(doc["data"])).hexdigest() == doc["sha256"],
        f"Corrupt embedded checksum: {path}",
    )
    return doc["data"]


def build(raw, candidate_root, routes_path, output):
    transport = run_path("scc/transport17.py")
    row = transport["row"]
    pop = Population.parse(
        json.loads(Path("configs/transport17.json").read_text())["population"]
    )
    grid = Grid(**json.loads(Path("configs/transport17.json").read_text())["grid"])

    routes = Routes(**json.loads(routes_path.read_text()))
    image = (candidate_root / "deploy" / "image.sha256").read_text().split()[0]
    require(len(image) == 64, "Missing reviewed SIF identity")

    first = json.loads((candidate_root / "first10" / "candidate.json").read_text())
    second = json.loads((candidate_root / "next10" / "candidate.json").read_text())
    require(first["bank_id"] == second["bank_id"], "Stage bank identity mismatch")
    principal = dict(
        first,
        mode="principal",
        trials=[*first["trials"], *second["trials"]],
    )
    principal_trials = {t["id"]: t for t in principal["trials"]}
    require(len(principal_trials) == 3000, "Principal ledger is not 3000 trials")

    stage_banks = {}
    stage_manifest_banks = {
        "first10": "85298a9bb9717506c028abaf23e12622b27895c367271f36e70f7547ba97ef30",
        "next10": "3314d0ff9b2f45de5ee307b35dba06f8e5452400e8aea0cd5dbe840fb9ab2ed7",
    }
    valid_entries = []
    excluded_entries = []
    invalid_counts = Counter()
    for stage, expected_valid, expected_invalid in (
        ("first10", 1492, 8),
        ("next10", 1495, 5),
    ):
        folder = raw / stage
        valid_paths = sorted(folder.glob("part-*.json"))
        invalid_paths = sorted(folder.glob("invalid-*.json"))
        require(
            (len(valid_paths), len(invalid_paths))
            == (expected_valid, expected_invalid),
            f"{stage}: unexpected inventory",
        )
        manifest = envelope(folder / "manifest.json")
        stage_data = json.loads((candidate_root / stage / "candidate.json").read_text())
        require(stage_data["mode"] == stage, f"{stage}: candidate mode mismatch")
        require(manifest["image"] == image, f"{stage}: wrong image")
        require(
            manifest["bank"] == stage_manifest_banks[stage],
            f"{stage}: wrong bound-bank digest",
        )
        require(manifest["count"] == 150, f"{stage}: wrong task count")
        stage_banks[stage] = manifest["bank"]

        stage_trial_ids = {t["id"] for t in stage_data["trials"]}
        require(len(stage_trial_ids) == 1500, f"{stage}: incomplete stage ledger")

        seen = set()
        for path in valid_paths:
            data = envelope(path)
            key, result = data["key"], data["result"]
            trial_id = key["id"]
            require(
                trial_id in stage_trial_ids, f"{stage}: accepted trial outside stage"
            )
            require(trial_id not in seen, f"{stage}: duplicate accepted trial")
            seen.add(trial_id)
            require(key["bank"] == manifest["bank"], f"{stage}: accepted bank mismatch")
            require(key["image"] == image, f"{stage}: accepted image mismatch")
            params = next(
                t["params"] for t in stage_data["trials"] if t["id"] == trial_id
            )
            row(params, result)
            require(
                result["scenario"]["scenario_id"] == params["scenario"]["scenario_id"],
                f"{stage}: scenario mismatch",
            )
            require(result["cell"] == params["cell"], f"{stage}: cell mismatch")
            duration = routes.seconds(
                Outcome[result["outcome"]],
                result["simulated"],
                result["diagnostics"]["returned"],
            )
            record = dict(result)
            record["trial_id"] = trial_id
            record["duration"] = duration
            record["stage"] = stage
            valid_entries.append(record)

        for path in invalid_paths:
            data = envelope(path)
            key = data["key"]
            trial_id = key["id"]
            require(
                trial_id in stage_trial_ids, f"{stage}: excluded trial outside stage"
            )
            require(trial_id not in seen, f"{stage}: accepted/excluded overlap")
            seen.add(trial_id)
            require(key["bank"] == manifest["bank"], f"{stage}: excluded bank mismatch")
            require(key["image"] == image, f"{stage}: excluded image mismatch")
            params = next(
                t["params"] for t in stage_data["trials"] if t["id"] == trial_id
            )
            cause = (
                "outside_verified_cradle_command_domain"
                if data["error"] == "ValueError"
                else "unresolved_endpoint_or_inconsistent_escape"
            )
            invalid_counts[cause] += 1
            excluded_entries.append(
                {
                    "trial_id": trial_id,
                    "index": key["index"],
                    "stage": stage,
                    "cell": params["cell"],
                    "scenario_id": params["scenario"]["scenario_id"],
                    "error": data["error"],
                    "cause": cause,
                }
            )

    accepted_ids = {r["trial_id"] for r in valid_entries}
    excluded_ids = {r["trial_id"] for r in excluded_entries}
    expected_ids = set(principal_trials)
    require(len(valid_entries) == 2987, "Unexpected accepted record count")
    require(len(excluded_entries) == 13, "Unexpected excluded record count")
    require(accepted_ids & excluded_ids == set(), "Accepted/excluded overlap")
    require(accepted_ids | excluded_ids == expected_ids, "Incomplete principal ledger")

    accepted_ledger = []
    for r in valid_entries:
        params = principal_trials[r["trial_id"]]["params"]
        accepted_ledger.append(
            {
                "trial_id": r["trial_id"],
                "index": next(
                    i
                    for i, t in enumerate(principal["trials"])
                    if t["id"] == r["trial_id"]
                ),
                "stage": r["stage"],
                "cell": params["cell"],
                "scenario_id": params["scenario"]["scenario_id"],
                "history": params["history"],
            }
        )

    repair_folder = raw / "repair"
    repair_records = sorted(repair_folder.glob("part-*.json"))
    require(len(repair_records) == 3, "Unexpected repair inventory")
    require(not list(repair_folder.glob("invalid-*")), "Unexpected repair invalids")
    repair_summary = []
    for path in repair_records:
        data = envelope(path)
        repair_summary.append(
            {
                "trial_id": data["key"]["id"],
                "index": data["key"]["index"],
                "cell": data["result"]["cell"],
                "scenario_id": data["result"]["id"],
                "outcome": data["result"]["outcome"],
            }
        )

    counts = defaultdict(Counter)
    for r in valid_entries:
        counts[tuple(r["cell"])][r["outcome"]] += 1
    require(len(counts) == 150, "Incomplete accepted cell count")
    axes = [sorted({cell[i] for cell in counts}) for i in range(3)]
    require(
        set(counts) == set(__import__("itertools").product(*axes)),
        "Incomplete Cartesian grid",
    )

    count_rows = []
    for cell in sorted(counts):
        c = counts[cell]
        n = sum(c.values())
        require(n > 0, f"Empty empirical cell: {cell}")
        count_rows.append(
            {
                "cell": list(cell),
                "N": n,
                "SUCCESS": c["SUCCESS"],
                "FAILED": c["FAILED"],
                "DROP": c["DROP"],
                "p_success": c["SUCCESS"] / n,
                "p_failed": c["FAILED"] / n,
                "p_drop": c["DROP"] / n,
            }
        )

    domain = {
        "population": asdict(pop),
        "grid": asdict(grid),
        "opening": 0.06,
        "min_z": 0.05,
        "implementation": principal["implementation"],
        "apparatus": json.loads(Path("configs/cartesian-synthetic.json").read_text())[
            "platform"
        ],
        "cradle": json.loads(Path("configs/cradle-synthetic.json").read_text()),
        "mesh": "WB1.4 3x3x3 full, lumped generalized bonds",
        "dt": 0.00025,
        "protocol": "qualify.run P only, 85% bilateral admission, gamma=1 tau=.2 damping=.25",
        "outcome_definition": "delivery.classify v2",
        "work_definition": "integrated numerical jaw friction J",
        "image": image,
    }
    result = {
        "domain": domain,
        "source": "production",
        "schema": "population-joint-v1-r1",
        "complete": True,
        "synthetic": False,
        "namespace": "characterization",
        "bank_id": principal["bank_id"],
        "seed": principal["workpieces"]["metadata"]["seed"],
        "trial_ids": [s["scenario_id"] for s in principal["workpieces"]["scenarios"]],
        "trial_ledger": {
            "expected": sorted(expected_ids),
            "accepted": accepted_ledger,
            "excluded": excluded_entries,
            "repair": {
                "bank_id": "1100b1fe201fdd87bdeb992e35d565ae61c9a0ed95a8a3586719e4eaf14ce801",
                "count": 3,
                "included": False,
                "records": repair_summary,
            },
        },
        "records": valid_entries,
        "counts": count_rows,
        "routes": vars(routes),
        "reconciliation": {
            "version": "wb18b-r1",
            "accepted": len(valid_entries),
            "excluded": len(excluded_entries),
            "invalid_causes": dict(invalid_counts),
            "stage_banks": stage_banks,
            "repair_disposition": "diagnostic-only",
        },
        "run_sha256": identity(principal),
    }
    pin = identity(result)
    Transport(
        result,
        grid,
        pop,
        source="production",
        expected_digest=pin,
    )
    output.mkdir(parents=True, exist_ok=True)
    (output / "transport.json").write_text(json.dumps(result, indent=2, sort_keys=True))
    (output / "transport.sha256").write_text(pin)
    return result, pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("candidate_root", type=Path)
    parser.add_argument("--routes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result, pin = build(args.raw, args.candidate_root, args.routes, args.output)
    print("transport SHA256", pin)
    print(
        "accepted",
        len(result["records"]),
        "excluded",
        len(result["trial_ledger"]["excluded"]),
    )


if __name__ == "__main__":
    main()
