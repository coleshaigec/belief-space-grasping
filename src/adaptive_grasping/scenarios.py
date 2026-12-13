"""Indexed scenario generation and reusable, content-identified banks."""

import hashlib
import json
import math
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from adaptive_grasping.mechanics import finite, nonnegative, positive

Namespace = Literal["characterization", "evaluation", "calibration"]
NAMESPACES = {
    "characterization": 1,
    "evaluation": 2,
    "calibration": 3,
}
GENERATOR = "ellipsoid-uniform-pcg64-v1"
SCHEMA = 1


def identity(value: object) -> str:
    content = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(content.encode()).hexdigest()


def write_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


@dataclass(frozen=True)
class Interval:
    low: float
    high: float

    def __post_init__(self) -> None:
        low = finite(self.low, "low")
        high = finite(self.high, "high")
        if low > high:
            raise ValueError("distribution bounds must be ordered")
        if not math.isfinite(high - low):
            raise ValueError("distribution width must be finite")

    @classmethod
    def parse(cls, value: Any) -> "Interval":
        if isinstance(value, (list, tuple)) and len(value) == 2:
            return cls(finite(value[0], "low"), finite(value[1], "high"))
        number = finite(value, "fixed value")
        return cls(number, number)

    def sample(self, rng: np.random.Generator) -> float:
        return (
            self.low
            if self.low == self.high
            else float(rng.uniform(self.low, self.high))
        )


@dataclass(frozen=True)
class Population:
    radius: Interval
    aspect_b: Interval
    aspect_c: Interval
    density: Interval
    position: tuple[Interval, Interval, Interval]
    rotation_xyz: tuple[Interval, Interval, Interval]

    def __post_init__(self) -> None:
        for name in ("radius", "aspect_b", "aspect_c", "density"):
            positive(getattr(self, name).low, name)

    @classmethod
    def parse(cls, data: dict[str, Any]) -> "Population":
        keys = {"radius", "aspect_b", "aspect_c", "density", "position", "rotation_xyz"}
        if not isinstance(data, dict) or set(data) != keys:
            raise ValueError(f"Population fields must be {sorted(keys)}")

        def axes(name: str) -> tuple[Interval, Interval, Interval]:
            values = data[name]
            if not isinstance(values, list) or len(values) != 3:
                raise ValueError(f"{name} requires three distributions")
            return (
                Interval.parse(values[0]),
                Interval.parse(values[1]),
                Interval.parse(values[2]),
            )

        return cls(
            Interval.parse(data["radius"]),
            Interval.parse(data["aspect_b"]),
            Interval.parse(data["aspect_c"]),
            Interval.parse(data["density"]),
            axes("position"),
            axes("rotation_xyz"),
        )


@dataclass(frozen=True)
class Geometry:
    a: float
    b: float
    c: float
    mass: float

    def __post_init__(self) -> None:
        for name in ("a", "b", "c", "mass"):
            positive(getattr(self, name), name)

    @property
    def volume(self) -> float:
        return ellipsoid_volume(self.a, self.b, self.c)

    @property
    def inertia(self) -> tuple[float, float, float]:
        """Homogeneous ellipsoid approximation about principal axes."""
        a, b, c = self.a, self.b, self.c
        return (
            self.mass * (b * b + c * c) / 5,
            self.mass * (a * a + c * c) / 5,
            self.mass * (a * a + b * b) / 5,
        )


def ellipsoid_volume(a: float, b: float, c: float) -> float:
    return (4 / 3) * math.pi * a * b * c


@dataclass(frozen=True)
class Specimen:
    geometry: Geometry
    stiffness: float
    friction: float

    def __post_init__(self) -> None:
        positive(self.stiffness, "stiffness")
        nonnegative(self.friction, "friction")


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    geometry: Geometry
    position: tuple[float, float, float]
    orientation_wxyz: tuple[float, float, float, float]


def _orientation(x: float, y: float, z: float) -> tuple[float, float, float, float]:
    # Active extrinsic rotations about fixed X, Y, then Z (Rz @ Ry @ Rx).
    cx, cy, cz = (math.cos(angle / 2) for angle in (x, y, z))
    sx, sy, sz = (math.sin(angle / 2) for angle in (x, y, z))
    return (
        cz * cy * cx + sz * sy * sx,
        cz * cy * sx - sz * sy * cx,
        cz * sy * cx + sz * cy * sx,
        sz * cy * cx - cz * sy * sx,
    )


@dataclass(frozen=True)
class BankSpec:
    population: Population
    namespace: Namespace
    seed: int
    count: int
    synthetic: bool = False

    def __post_init__(self) -> None:
        if self.namespace not in NAMESPACES:
            raise ValueError("Unknown scenario namespace")
        if type(self.synthetic) is not bool:
            raise TypeError("synthetic must be a boolean")
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError("Scenario seed must be a nonnegative integer")
        if type(self.count) is not int or not 0 < self.count <= 2**32:
            raise ValueError("Scenario count must be in [1, 2**32]")

    @property
    def metadata(self) -> dict[str, Any]:
        population = asdict(self.population)
        return {
            "schema_version": SCHEMA,
            "generator": GENERATOR,
            "numpy": np.__version__,
            "population": population,
            "population_id": identity(population),
            "namespace": self.namespace,
            "namespace_key": NAMESPACES[self.namespace],
            "seed": self.seed,
            "count": self.count,
            "synthetic": self.synthetic,
        }

    def sample(self, index: int) -> Scenario:
        if type(index) is not int or not 0 <= index < self.count:
            raise ValueError("Scenario index out of range")
        rng = np.random.Generator(
            np.random.PCG64(
                np.random.SeedSequence(
                    self.seed, spawn_key=(NAMESPACES[self.namespace], index)
                )
            )
        )
        p = self.population
        a = p.radius.sample(rng)
        b = a * p.aspect_b.sample(rng)
        c = a * p.aspect_c.sample(rng)
        geometry = Geometry(a, b, c, p.density.sample(rng) * ellipsoid_volume(a, b, c))
        px, py, pz = (axis.sample(rng) for axis in p.position)
        rx, ry, rz = (axis.sample(rng) for axis in p.rotation_xyz)
        return Scenario(
            _scenario_id(self.metadata, index),
            geometry,
            (px, py, pz),
            _orientation(rx, ry, rz),
        )


def _scenario_id(metadata: dict[str, Any], index: int) -> str:
    # Exclude bank size so increasing the bank preserves existing scenario IDs.
    return identity(
        [{key: value for key, value in metadata.items() if key != "count"}, index]
    )


@dataclass(frozen=True)
class ScenarioBank:
    bank_id: str
    metadata: dict[str, Any]
    scenarios: tuple[Scenario, ...]

    def __iter__(self) -> Iterator[Scenario]:
        return iter(self.scenarios)


def generate_bank(
    spec: BankSpec, path: Path, check_interrupted: Callable[[], None] = lambda: None
) -> ScenarioBank:
    records = []
    for index in range(spec.count):
        check_interrupted()
        records.append(asdict(spec.sample(index)))
    payload = {"metadata": spec.metadata, "scenarios": records}
    bank_id = identity(payload)
    if path.exists():
        raise FileExistsError(path)
    write_json(path, {"bank_id": bank_id, **payload})
    return load_bank(path)


def load_bank(path: Path) -> ScenarioBank:
    document = json.loads(path.read_text())
    if not isinstance(document, dict) or set(document) != {
        "metadata",
        "scenarios",
        "bank_id",
    }:
        raise ValueError("Malformed scenario bank")
    payload = {"metadata": document["metadata"], "scenarios": document["scenarios"]}
    bank_id = identity(payload)
    metadata = payload["metadata"]
    records = payload["scenarios"]
    if (
        not isinstance(metadata, dict)
        or type(metadata.get("synthetic")) is not bool
        or not isinstance(records, list)
        or bank_id != document["bank_id"]
        or metadata["schema_version"] != SCHEMA
        or metadata["generator"] != GENERATOR
        or metadata["population_id"] != identity(metadata["population"])
        or metadata["namespace_key"] != NAMESPACES.get(metadata["namespace"])
        or type(metadata["seed"]) is not int
        or metadata["seed"] < 0
        or not records
        or len(records) != metadata["count"]
    ):
        raise ValueError("Scenario bank integrity or schema mismatch")

    scenarios = []
    for index, record in enumerate(records):
        scenario_id = _scenario_id(metadata, index)
        if record["scenario_id"] != scenario_id:
            raise ValueError("Unexpected scenario ID")
        px, py, pz = (finite(value, "position") for value in record["position"])
        w, x, y, z = (
            finite(value, "orientation") for value in record["orientation_wxyz"]
        )
        if not math.isclose(math.hypot(w, x, y, z), 1, abs_tol=1e-12, rel_tol=0):
            raise ValueError("Orientation must be a unit quaternion")
        scenarios.append(
            Scenario(
                scenario_id, Geometry(**record["geometry"]), (px, py, pz), (w, x, y, z)
            )
        )
    return ScenarioBank(bank_id, metadata, tuple(scenarios))
