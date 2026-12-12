"""Offline Bernoulli aggregation and versioned characterization artifacts."""

import csv
import hashlib
import json
import os
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from itertools import pairwise, product
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import numpy as np
from numpy.typing import NDArray

from adaptive_grasping.mechanics import finite
from adaptive_grasping.scenarios import (
    Scenario,
    ScenarioBank,
    Specimen,
    identity,
    load_bank,
    write_json,
)

SCHEMA = 2
TrialEvaluator = Callable[[Scenario, Specimen, float], int]


@dataclass(frozen=True)
class Grid:
    stiffness: tuple[float, ...]
    friction: tuple[float, ...]
    force: tuple[float, ...]

    def __post_init__(self) -> None:
        for name in ("stiffness", "friction", "force"):
            axis = getattr(self, name)
            values = tuple(finite(value, name) for value in axis)
            if not values or any(a >= b for a, b in pairwise(values)):
                raise ValueError(
                    f"{name} grid must be nonempty and strictly increasing"
                )
            if values[0] < 0 or (name != "friction" and values[0] == 0):
                raise ValueError(f"Invalid {name} grid minimum")
            object.__setattr__(self, name, values)

    @property
    def shape(self) -> tuple[int, int, int]:
        return len(self.stiffness), len(self.friction), len(self.force)

    def cells(self) -> Iterator[tuple[int, int, int]]:
        return product(
            range(len(self.stiffness)),
            range(len(self.friction)),
            range(len(self.force)),
        )


@dataclass(frozen=True)
class Compatibility:
    grid: Grid
    bank_id: str
    scenario_count: int
    physical_config: dict[str, Any]
    protocol_id: str
    outcome_id: str
    evaluator_id: str
    synthetic: bool


@dataclass(frozen=True)
class Characterization:
    grid: Grid
    completed_trials: NDArray[np.int64]
    failures: NDArray[np.int64]
    probabilities: NDArray[np.float64]

    def probability(self, stiffness: float, friction: float, force: float) -> float:
        try:
            i = self.grid.stiffness.index(stiffness)
            j = self.grid.friction.index(friction)
            k = self.grid.force.index(force)
        except ValueError as error:
            raise KeyError((stiffness, friction, force)) from error
        if not self.completed_trials[i, j, k]:
            raise LookupError("No completed trials for cell")
        return float(self.probabilities[i, j, k])

    def draw(
        self, stiffness: float, friction: float, force: float, rng: np.random.Generator
    ) -> int:
        return int(rng.random() < self.probability(stiffness, friction, force))


def _checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _estimate(
    failures: NDArray[np.int64], completed: NDArray[np.int64]
) -> NDArray[np.float64]:
    return np.divide(
        failures, completed, out=np.full(completed.shape, np.nan), where=completed != 0
    )


def characterize(
    bank: ScenarioBank,
    expected: Compatibility,
    evaluate: TrialEvaluator,
    destination: Path,
    provenance: dict[str, Any],
    check_interrupted: Callable[[], None],
) -> None:
    if (
        bank.metadata["namespace"] != "characterization"
        or bank.bank_id != expected.bank_id
        or len(bank.scenarios) != expected.scenario_count
    ):
        raise ValueError("Incompatible characterization scenario bank")
    if type(bank.metadata.get("synthetic")) is not bool:
        raise ValueError("Scenario bank requires an explicit synthetic flag")
    if bank.metadata["synthetic"] and not expected.synthetic:
        raise ValueError(
            "A synthetic scenario bank requires synthetic characterization"
        )
    grid = expected.grid
    completed = np.zeros(grid.shape, dtype=np.int64)
    failures = np.zeros_like(completed)
    compatibility = asdict(expected)
    manifest_path = destination / "characterization.json"
    manifest = {
        "schema_version": SCHEMA,
        "status": "running",
        "compatibility": compatibility,
        "compatibility_id": identity(compatibility),
        "provenance": provenance,
    }
    bank_path = destination / "evidence-bank.json"
    for path in (
        manifest_path,
        bank_path,
        destination / "trials.csv",
        destination / "counts.npz",
    ):
        if path.exists():
            raise FileExistsError(path)
    write_json(bank_path, asdict(bank))
    if load_bank(bank_path) != bank:
        raise ValueError("Scenario bank round trip failed")
    write_json(manifest_path, manifest)

    def publish() -> None:
        temporary = destination / "counts.tmp.npz"
        np.savez_compressed(
            temporary,
            stiffness=grid.stiffness,
            friction=grid.friction,
            force=grid.force,
            completed_trials=completed,
            failures=failures,
            probabilities=_estimate(failures, completed),
        )
        manifest["tensor_sha256"] = _checksum(temporary)
        temporary.replace(destination / "counts.npz")
        if manifest["status"] == "completed":
            manifest["ledger_sha256"] = _checksum(destination / "trials.csv")
            manifest["manifest_id"] = identity(manifest)
        write_json(manifest_path, manifest)

    try:
        with (destination / "trials.csv").open("x", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("i", "j", "l", "scenario_id", "failure"))
            stream.flush()
            for i, j, k in grid.cells():
                stiffness, friction, force = (
                    grid.stiffness[i],
                    grid.friction[j],
                    grid.force[k],
                )
                for scenario in bank:
                    check_interrupted()
                    outcome = evaluate(
                        scenario,
                        Specimen(scenario.geometry, stiffness, friction),
                        force,
                    )
                    if type(outcome) is not int or outcome not in (0, 1):
                        raise ValueError("Trial evaluator must return integer 0 or 1")
                    writer.writerow((i, j, k, scenario.scenario_id, outcome))
                    stream.flush()
                    os.fsync(stream.fileno())
                    completed[i, j, k] += 1
                    failures[i, j, k] += outcome
                check_interrupted()
    except BaseException:
        manifest["status"] = "incomplete"
        publish()
        raise
    manifest["status"] = "completed"
    publish()


def _verify_ledger(
    directory: Path, expected: Compatibility, failures: NDArray[np.int64]
) -> None:
    bank = load_bank(directory / "evidence-bank.json")
    if (
        bank.bank_id != expected.bank_id
        or bank.metadata["namespace"] != "characterization"
        or len(bank.scenarios) != expected.scenario_count
        or (bank.metadata["synthetic"] and not expected.synthetic)
    ):
        raise ValueError("Incompatible evidence bank")
    original = directory / "scenario-bank.json"
    if original.exists() and load_bank(original) != bank:
        raise ValueError("Local scenario bank differs from evidence")
    ids = {s.scenario_id: n for n, s in enumerate(bank)}
    seen = np.zeros((*expected.grid.shape, len(ids)), dtype=bool)
    totals = np.zeros_like(failures)
    with (directory / "trials.csv").open(newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != ["i", "j", "l", "scenario_id", "failure"]:
            raise ValueError("Invalid ledger header")
        for a, b, c, sid, result in reader:
            cell = (int(a), int(b), int(c))
            if (
                any(
                    not 0 <= i < limit
                    for i, limit in zip(cell, expected.grid.shape, strict=True)
                )
                or result not in ("0", "1")
                or sid not in ids
            ):
                raise ValueError("Invalid ledger key or outcome")
            key = (*cell, ids[sid])
            if seen[key]:
                raise ValueError("Duplicate ledger key")
            seen[key] = True
            totals[cell] += int(result)
    if not seen.all() or not np.array_equal(totals, failures):
        raise ValueError("Ledger coverage or failure counts disagree")


def load_characterization(
    directory: Path, expected: Compatibility, *, allow_synthetic: bool = False
) -> Characterization:
    """Require a complete artifact and exact caller-supplied compatibility."""
    try:
        document = json.loads((directory / "characterization.json").read_text())
        if (
            not isinstance(document, dict)
            or type(document.get("schema_version")) is not int
            or document["schema_version"] != SCHEMA
            or not isinstance(document.get("provenance"), dict)
            or document["status"] != "completed"
            or identity(document["compatibility"]) != document["compatibility_id"]
            or document["compatibility_id"] != identity(asdict(expected))
            or (expected.synthetic and not allow_synthetic)
        ):
            raise ValueError(
                "Incomplete, incompatible, or disallowed synthetic characterization"
            )
        path = directory / "counts.npz"
        if _checksum(path) != document["tensor_sha256"]:
            raise ValueError("Characterization tensor checksum mismatch")
        with np.load(path, allow_pickle=False) as arrays:
            fields = {
                "stiffness",
                "friction",
                "force",
                "completed_trials",
                "failures",
                "probabilities",
            }
            if len(arrays.files) != len(fields) or set(arrays.files) != fields:
                raise ValueError("Invalid characterization tensor fields")
            grid = expected.grid
            for name in ("stiffness", "friction", "force"):
                if arrays[name].dtype != np.float64 or not np.array_equal(
                    arrays[name], getattr(grid, name)
                ):
                    raise ValueError(f"Invalid characterization {name} axis")
            completed, failures, probabilities = (
                arrays[name]
                for name in ("completed_trials", "failures", "probabilities")
            )
        if (
            completed.dtype != np.int64
            or failures.dtype != np.int64
            or probabilities.dtype != np.float64
            or any(
                array.shape != grid.shape
                for array in (completed, failures, probabilities)
            )
            or expected.scenario_count <= 0
            or np.any(completed != expected.scenario_count)
            or np.any(failures < 0)
            or np.any(failures > completed)
            or not np.array_equal(probabilities, _estimate(failures, completed))
        ):
            raise ValueError("Invalid characterization counts or probabilities")
        if _checksum(directory / "trials.csv") != document["ledger_sha256"]:
            raise ValueError("Ledger checksum mismatch")
        _verify_ledger(directory, expected, failures)
        if document.pop("manifest_id") != identity(document):
            raise ValueError("Manifest checksum mismatch")
    except (csv.Error, OSError, KeyError, TypeError, BadZipFile, EOFError) as error:
        raise ValueError("Malformed characterization artifact") from error
    for array in (completed, failures, probabilities):
        array.setflags(write=False)
    return Characterization(grid, completed, failures, probabilities)
