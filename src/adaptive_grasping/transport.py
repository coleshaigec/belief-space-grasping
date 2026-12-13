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
        if (
            source not in ("synthetic", "calibration", "production")
            or artifact["source"] != source
            or artifact["schema"] != ("population-joint-v1" if mixed else "joint-v1")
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
            if ids != [r["scenario_id"] for r in scenarios] or artifact[
                "bank_id"
            ] != identity({"metadata": bank.metadata, "scenarios": scenarios}):
                raise ValueError(
                    "Incompatible characterization population or scenario order"
                )
        ledger = {}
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
        if set(ledger) != set(product(grid.stiffness, grid.friction, grid.force, ids)):
            raise ValueError("Incomplete or unexpected transport coverage")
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
