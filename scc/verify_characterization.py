"""Independent cross-check and sensitivity report for WB1.8b."""

import argparse
import csv
import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path

from adaptive_grasping.delivery import Routes
from adaptive_grasping.economics import Outcome


def verify(artifact_path, audit_path, routes_path, output):
    artifact = json.loads(artifact_path.read_text())
    require = lambda c, m: (_ for _ in ()).throw(ValueError(m)) if not c else None
    pin = hashlib.sha256(
        json.dumps(
            artifact, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()
    require(artifact["schema"] == "population-joint-v1-r1", "Wrong artifact schema")
    require(artifact["source"] == "production", "Artifact is not production")
    require(len(artifact["records"]) == 2987, "Wrong accepted count")
    ledger = artifact["trial_ledger"]
    require(len(ledger["expected"]) == 3000, "Wrong expected ledger")
    require(len(ledger["accepted"]) == 2987, "Wrong accepted ledger")
    require(len(ledger["excluded"]) == 13, "Wrong exclusion ledger")
    accepted = {r["trial_id"] for r in ledger["accepted"]}
    excluded = {r["trial_id"] for r in ledger["excluded"]}
    require(not accepted & excluded, "Accepted/excluded overlap")
    require(
        accepted | excluded == set(ledger["expected"]), "Ledger disjointness failure"
    )
    require(ledger["repair"]["included"] is False, "Repair substituted into production")

    expected = {}
    with audit_path.open(newline="") as f:
        for r in csv.DictReader(f):
            cell = (
                float(r["k"]),
                float(r["mu"]),
                float(r["force"]),
            )
            expected[cell] = (
                int(r["n_valid"]),
                int(r["SUCCESS"]),
                int(r["FAILED"]),
                int(r["DROP"]),
            )
    counts = {tuple(r["cell"]): r for r in artifact["counts"]}
    require(len(counts) == 150, "Missing characterization cells")
    max_probability_discrepancy = 0.0
    discrepancies = []
    for cell, audit in expected.items():
        n, success, failed, drop = audit
        actual = counts[cell]
        if (
            actual["N"] != n
            or actual["SUCCESS"] != success
            or actual["FAILED"] != failed
            or actual["DROP"] != drop
        ):
            discrepancies.append(
                {
                    "cell": cell,
                    "audit": [n, success, failed, drop],
                    "artifact": [
                        actual["N"],
                        actual["SUCCESS"],
                        actual["FAILED"],
                        actual["DROP"],
                    ],
                }
            )
        delta = abs(actual["p_success"] - success / n)
        max_probability_discrepancy = max(max_probability_discrepancy, delta)
    require(not discrepancies, f"Audit count discrepancies: {discrepancies}")
    require(
        max_probability_discrepancy <= 1e-15,
        "Success probability discrepancy exceeds tolerance",
    )

    sensitivity = []
    for row in artifact["counts"]:
        m = 20 - row["N"]
        if m:
            s = row["SUCCESS"]
            sensitivity.append(
                {
                    "cell": row["cell"],
                    "valid": row["N"],
                    "excluded": m,
                    "success": s,
                    "empirical_p_success": s / row["N"],
                    "lower_extreme_p_success": s / 20,
                    "upper_extreme_p_success": (s + m) / 20,
                    "missingness_note": "Missingness may depend on physical regime",
                }
            )
    require(len(sensitivity) == 9, "Expected nine affected cells")

    routes = Routes(**json.loads(routes_path.read_text()))
    durations = {
        "success": routes.seconds(Outcome.SUCCESS, 3.75, True),
        "failed": routes.seconds(Outcome.FAILED, 2.75, False),
        "drop": routes.seconds(Outcome.DROP, 2.75, False),
        "diversion": routes.seconds(Outcome.DIVERT, 0, False),
    }
    require(
        durations
        == {
            "success": 4.0,
            "failed": 4.5,
            "drop": 6.0,
            "diversion": 0.75,
        },
        f"Unexpected route durations: {durations}",
    )

    success_surface = defaultdict(dict)
    force_exceptions = []
    friction_exceptions = []
    for row in artifact["counts"]:
        k, mu, force = row["cell"]
        success_surface[k][(mu, force)] = row["p_success"]
    for k, surface in success_surface.items():
        for mu in sorted({x[0] for x in surface}):
            xs = sorted((force, p) for (m, force), p in surface.items() if m == mu)
            if any(b[1] + 1e-12 < a[1] for a, b in itertools.pairwise(xs)):
                force_exceptions.append({"stiffness": k, "friction": mu})
        for force in sorted({x[1] for x in surface}):
            xs = sorted((mu, p) for (mu, f), p in surface.items() if f == force)
            if any(b[1] + 1e-12 < a[1] for a, b in itertools.pairwise(xs)):
                friction_exceptions.append({"stiffness": k, "force": force})

    report = {
        "artifact_sha256": pin,
        "accepted": len(artifact["records"]),
        "excluded": len(ledger["excluded"]),
        "outcomes": dict(
            __import__("collections").Counter(r["outcome"] for r in artifact["records"])
        ),
        "coverage": dict(
            __import__("collections").Counter(r["N"] for r in artifact["counts"])
        ),
        "maximum_probability_discrepancy": max_probability_discrepancy,
        "count_discrepancies": discrepancies,
        "missing_outcome_sensitivity": sensitivity,
        "route_durations": durations,
        "force_monotonicity_exceptions": force_exceptions,
        "friction_monotonicity_exceptions": friction_exceptions,
        "physical_check": "preliminary plausibility only, not physical model validation",
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "verification.json").write_text(
        json.dumps(report, indent=2, sort_keys=True)
    )
    with (output / "missing-outcome-sensitivity.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "k",
                "mu",
                "force",
                "valid",
                "excluded",
                "success",
                "empirical_p_success",
                "lower_extreme_p_success",
                "upper_extreme_p_success",
                "missingness_note",
            ],
        )
        writer.writeheader()
        for row in sensitivity:
            k, mu, force = row["cell"]
            writer.writerow(
                {
                    "k": k,
                    "mu": mu,
                    "force": force,
                    "valid": row["valid"],
                    "excluded": row["excluded"],
                    "success": row["success"],
                    "empirical_p_success": row["empirical_p_success"],
                    "lower_extreme_p_success": row["lower_extreme_p_success"],
                    "upper_extreme_p_success": row["upper_extreme_p_success"],
                    "missingness_note": row["missingness_note"],
                }
            )
    print(json.dumps(report, indent=2, sort_keys=True))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--routes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verify(args.artifact, args.audit, args.routes, args.output)


if __name__ == "__main__":
    main()
