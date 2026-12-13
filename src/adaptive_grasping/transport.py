"""Population-averaged joint transport records. Pin the externally reviewed artifact digest."""

import math
from dataclasses import asdict, dataclass
from itertools import product

from adaptive_grasping.characterization import Grid
from adaptive_grasping.decision import Evidence, Grasp
from adaptive_grasping.economics import Outcome, Terminal
from adaptive_grasping.mechanics import nonnegative, positive
from adaptive_grasping.scenarios import BankSpec, Geometry, Population, identity


def nominal(g: Geometry):
    if not all(
        math.isclose(a, b, rel_tol=1e-12)
        for a, b in zip(
            (g.a, g.b, g.c, g.mass), (0.03, 0.025, 0.02, math.pi * 0.02), strict=True
        )
    ):
        raise ValueError("Outside fixed nominal geometry and mass")


@dataclass(frozen=True, init=False)
class Transport:
    grid: Grid
    geometry: Geometry | Population
    source: str
    digest: str
    actions: tuple[Evidence, ...]

    def __init__(
        self,
        artifact: dict,
        grid: Grid,
        geometry: Geometry | Population,
        *,
        source: str,
        expected_digest: str,
    ):
        mixed = isinstance(geometry, Population)
        if isinstance(geometry, Geometry):
            nominal(geometry)
        digest = identity(artifact)
        if not expected_digest or digest != expected_digest:
            raise ValueError("Unreviewed or corrupt transport artifact")
        meta = artifact["domain"]
        reconciled = artifact["schema"] == "population-joint-v1-r1"
        if (
            source not in ("synthetic", "calibration", "production")
            or artifact["source"] != source
            or artifact["schema"]
            not in (
                "population-joint-v1",
                "population-joint-v1-r1",
                "joint-v1",
            )
            or (reconciled and mixed is not True)
            or (artifact["schema"] == "joint-v1" and mixed)
            or (artifact["schema"] == "population-joint-v1" and not mixed)
            or artifact["complete"] is not True
            or artifact["synthetic"] is not (source == "synthetic")
            or artifact["namespace"] != "characterization"
            or not artifact["bank_id"]
            or type(artifact["seed"]) is not int
            or artifact["seed"] < 0
            or identity(meta["population" if mixed else "geometry"])
            != identity(asdict(geometry))
            or Grid(**meta["grid"]) != grid
            or meta["opening"] != 0.06
            or meta["min_z"] != 0.05
            or not all(
                meta[k]
                for k in (
                    "implementation",
                    "apparatus",
                    "cradle",
                    "mesh",
                    "protocol",
                    "outcome_definition",
                    "work_definition",
                )
            )
            or meta["cradle"]["height"] != 0.0062
        ):
            raise ValueError("Incompatible transport domain")
        positive(meta["dt"], "mesh step")
        ids = artifact["trial_ids"]
        if (
            not ids
            or any(not isinstance(i, str) or not i for i in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("Invalid trial identities")
        if isinstance(geometry, Population):
            bank = BankSpec(
                geometry,
                "characterization",
                artifact["seed"],
                len(ids),
                artifact["synthetic"],
            )
            scenarios = [asdict(bank.sample(i)) for i in range(bank.count)]
            if ids != [r["scenario_id"] for r in scenarios]:
                raise ValueError("Incompatible characterization scenario order")
            if reconciled:
                # Hash the exact archived bank. Local RNG transforms and trig
                # differ at roundoff across libm/CPU builds even with identical IDs.
                archived = {}
                for record in artifact["records"]:
                    key = record["id"]
                    original = record["scenario"]
                    if (
                        key != original["scenario_id"]
                        or archived.setdefault(key, original) != original
                    ):
                        raise ValueError("Conflicting archived scenario")
                if set(archived) != set(ids):
                    raise ValueError("Incomplete archived scenario coverage")
                for generated in scenarios:
                    saved = archived[generated["scenario_id"]]
                    for field in ("position", "orientation_wxyz", "geometry"):
                        left, right = generated[field], saved[field]
                        if field == "geometry":
                            left, right = (
                                tuple(left[k] for k in sorted(left)),
                                tuple(right[k] for k in sorted(right)),
                            )
                        if len(left) != len(right) or any(
                            not math.isclose(x, y, rel_tol=0, abs_tol=8 * math.ulp(1.0))
                            for x, y in zip(left, right, strict=True)
                        ):
                            raise ValueError(
                                "Archived scenario outside generator roundoff"
                            )
                scenarios = [archived[key] for key in ids]
            if artifact["bank_id"] != identity(
                {"metadata": bank.metadata, "scenarios": scenarios}
            ):
                raise ValueError(
                    "Incompatible characterization population or scenario order"
                )
        ledger = {}
        accepted = []
        if reconciled:
            reconciliation = artifact["trial_ledger"]
            if set(reconciliation) != {
                "expected",
                "accepted",
                "excluded",
                "repair",
            }:
                raise ValueError("Invalid reconciliation ledger")
            expected = reconciliation["expected"]
            accepted = reconciliation["accepted"]
            excluded = reconciliation["excluded"]
            if (
                not isinstance(expected, list)
                or not isinstance(accepted, list)
                or not isinstance(excluded, list)
                or len(expected) != 3000
                or len(set(expected)) != len(expected)
            ):
                raise ValueError("Invalid reconciliation trial ledger")
            accepted_ids = {row["trial_id"] for row in accepted}
            excluded_ids = {row["trial_id"] for row in excluded}
            if (
                len(accepted_ids) != len(accepted)
                or len(excluded_ids) != len(excluded)
                or accepted_ids & excluded_ids
                or accepted_ids | excluded_ids != set(expected)
            ):
                raise ValueError("Overlapping or missing trial reconciliation")
            repair = reconciliation["repair"]
            if (
                not isinstance(repair, dict)
                or repair.get("bank_id")
                != "1100b1fe201fdd87bdeb992e35d565ae61c9a0ed95a8a3586719e4eaf14ce801"
                or repair.get("included") is not False
                or repair.get("count") != 3
            ):
                raise ValueError("Unauthorized repair-bank reconciliation")
            by_trial = {row["trial_id"]: row for row in accepted}
            for r in artifact["records"]:
                if not all(
                    k in r
                    for k in (
                        "trial_id",
                        "cell",
                        "id",
                        "scenario",
                        "history",
                        "x",
                        "diagnostics",
                    )
                ):
                    raise ValueError("Incomplete reconciled terminal record")
                trial_id = r["trial_id"]
                if trial_id not in accepted_ids or trial_id not in by_trial:
                    raise ValueError("Unexpected or excluded reconciled trial")
                declaration = by_trial[trial_id]
                if (
                    tuple(r["cell"]) != tuple(declaration["cell"])
                    or r["id"] != declaration["scenario_id"]
                ):
                    raise ValueError("Incorrect reconciled trial identity")
                params = {
                    "scenario": r["scenario"],
                    "cell": list(r["cell"]),
                    "history": declaration.get("history", list(r["history"])),
                }
                if identity([meta["implementation"], params]) != trial_id:
                    raise ValueError(
                        "Trial does not match authoritative implementation"
                    )
                if r["scenario"]["scenario_id"] not in ids:
                    raise ValueError("Scenario outside principal characterization bank")
                key = (*r["cell"], trial_id)
                nonnegative(r["x"], "precommitment shortening")
                if (
                    r["x"] != 0
                    or r["history"]
                    or key in ledger
                    or not isinstance(r["history"], list)
                    or not r["diagnostics"]
                ):
                    raise ValueError("Duplicate row or invalid principal trial")
                ledger[key] = Terminal(
                    Outcome[r["outcome"]],
                    r["normal"],
                    r["work"],
                    r["duration"],
                )
            if set(ledger) != {(*row["cell"], row["trial_id"]) for row in accepted}:
                raise ValueError(
                    "Missing accepted record or unexpected transport coverage"
                )
            for cell in product(grid.stiffness, grid.friction, grid.force):
                seq = tuple(
                    ledger[(*cell, row["trial_id"])]
                    for row in accepted
                    if tuple(row["cell"]) == cell
                )
                if not seq:
                    raise ValueError("Empty reconciled empirical cell")
        else:
            for r in artifact["records"]:
                key = (*r["cell"], r["id"])
                nonnegative(r["x"], "precommitment shortening")
                if (
                    key in ledger
                    or not isinstance(r["history"], list)
                    or not r["diagnostics"]
                ):
                    raise ValueError("Duplicate row or missing diagnostics")
                ledger[key] = Terminal(
                    Outcome[r["outcome"]], r["normal"], r["work"], r["duration"]
                )
            if set(ledger) != set(
                product(grid.stiffness, grid.friction, grid.force, ids)
            ):
                raise ValueError("Incomplete or unexpected transport coverage")
        if reconciled:
            actions = tuple(
                Evidence(
                    grid,
                    Grasp(f),
                    identity(meta),
                    artifact["bank_id"],
                    source != "production",
                    {
                        (k, mu): tuple(
                            ledger[k, mu, f, row["trial_id"]]
                            for row in accepted
                            if tuple(row["cell"]) == (k, mu, f)
                        )
                        for k, mu in product(grid.stiffness, grid.friction)
                    },
                )
                for f in grid.force
            )
        else:
            actions = tuple(
                Evidence(
                    grid,
                    Grasp(f),
                    identity(meta),
                    artifact["bank_id"],
                    source != "production",
                    {
                        (k, mu): tuple(ledger[k, mu, f, i] for i in ids)
                        for k, mu in product(grid.stiffness, grid.friction)
                    },
                )
                for f in grid.force
            )
        object.__setattr__(self, "grid", grid)
        object.__setattr__(self, "geometry", geometry)
        object.__setattr__(self, "digest", digest)
        object.__setattr__(self, "source", source)
        object.__setattr__(self, "actions", actions)

    def accepts(self, g: Geometry):
        """Geometry is an integration variable. Check support without selecting a row."""
        p = self.geometry
        if isinstance(p, Geometry):
            return p == g
        return all(
            interval.low * (1 - 1e-12) <= x <= interval.high * (1 + 1e-12)
            for x, interval in (
                (g.a, p.radius),
                (g.b / g.a, p.aspect_b),
                (g.c / g.a, p.aspect_c),
                (g.mass / g.volume, p.density),
            )
        )

    def sample(self, k, mu, action, x, geometry, rng):
        """x is recorded by the runner for diagnostics, excluded from kernel indexing."""
        if not self.accepts(geometry):
            raise ValueError("Different workpiece")
        seq = self.actions[self.grid.force.index(action.force)].records[k, mu]
        return seq[rng.integers(len(seq))]
