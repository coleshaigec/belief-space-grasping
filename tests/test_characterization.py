import csv
import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from adaptive_grasping.characterization import (
    Compatibility,
    Grid,
    characterize,
    load_characterization,
)
from adaptive_grasping.scenarios import (
    BankSpec,
    Interval,
    Population,
    Scenario,
    Specimen,
    generate_bank,
    load_bank,
)

POPULATION = Population.parse(
    {
        "radius": [0.02, 0.03],
        "aspect_b": 1.1,
        "aspect_c": 0.9,
        "density": 1000,
        "position": [0, [-0.1, 0.1], 0.04],
        "rotation_xyz": [0, 0, math.pi / 2],
    }
)
SPEC = BankSpec(POPULATION, "characterization", 100, 3, synthetic=True)
GRID = Grid((100, 200), (0.1,), (1, 2))


def test_indexed_scenario_bank_reproducibility(tmp_path: Path) -> None:
    first_path, second_path = tmp_path / "first.json", tmp_path / "second.json"
    first = generate_bank(SPEC, first_path)
    second = generate_bank(SPEC, second_path)
    assert first == second == load_bank(first_path)
    assert first_path.read_bytes() == second_path.read_bytes()
    out_of_order = {index: SPEC.sample(index) for index in (2, 0, 1)}
    assert first.scenarios == tuple(out_of_order[index] for index in range(SPEC.count))
    assert replace(SPEC, count=4).sample(0) == SPEC.sample(0)
    assert len({scenario.scenario_id for scenario in first}) == SPEC.count
    other = replace(SPEC, namespace="evaluation")
    assert other.sample(0).scenario_id != SPEC.sample(0).scenario_id
    assert other.sample(0).geometry != SPEC.sample(0).geometry
    for scenario in first:
        geometry = scenario.geometry
        assert geometry.mass / geometry.volume == pytest.approx(1000)
        assert geometry.b / geometry.a == pytest.approx(1.1)
        assert geometry.c / geometry.a == pytest.approx(0.9)
        assert scenario.orientation_wxyz == pytest.approx((2**-0.5, 0, 0, 2**-0.5))
        assert geometry.inertia[0] == pytest.approx(
            geometry.mass * (geometry.b**2 + geometry.c**2) / 5
        )


def _expected(bank_id: str) -> Compatibility:
    return Compatibility(
        GRID,
        bank_id,
        SPEC.count,
        {"gamma": 0.2},
        "test-v1",
        "test-binary-v1",
        "test-evaluator-v1",
        True,
    )


def test_counts_common_scenarios_and_validated_lookup(tmp_path: Path) -> None:
    bank = generate_bank(SPEC, tmp_path / "bank.json")
    expected = _expected(bank.bank_id)
    grid = Grid((100, 200), (0.1, 0.2, 0.4), (1, 2, 4, 8))
    expected = replace(expected, grid=grid)
    scenario_ordinals = {scenario.scenario_id: n for n, scenario in enumerate(bank)}

    def evaluate(scenario: Scenario, specimen: Specimen, force: float) -> int:
        assert specimen.geometry == scenario.geometry
        cell_count = (
            2 * grid.stiffness.index(specimen.stiffness)
            + grid.friction.index(specimen.friction)
            + 3 * grid.force.index(force)
        ) % 4
        return int(scenario_ordinals[scenario.scenario_id] < cell_count)

    characterize(
        bank, expected, evaluate, tmp_path, {"simulator": "none"}, lambda: None
    )
    with pytest.raises(ValueError, match="synthetic"):
        load_characterization(tmp_path, expected)
    result = load_characterization(tmp_path, expected, allow_synthetic=True)
    expected_failures = [
        [[0, 3, 2, 1], [1, 0, 3, 2], [2, 1, 0, 3]],
        [[2, 1, 0, 3], [3, 2, 1, 0], [0, 3, 2, 1]],
    ]
    assert result.completed_trials.shape == (2, 3, 4)
    assert np.all(result.completed_trials == 3)
    assert result.failures.tolist() == expected_failures
    np.testing.assert_array_equal(result.probabilities, np.array(expected_failures) / 3)
    assert result.probability(100, 0.2, 1) == pytest.approx(1 / 3)
    assert result.draw(200, 0.2, 1, np.random.default_rng(1)) == 1
    with pytest.raises(KeyError):
        result.probability(101, 0.1, 1)
    with (tmp_path / "trials.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    for offset in range(0, len(rows), 3):
        assert [row["scenario_id"] for row in rows[offset : offset + 3]] == [
            scenario.scenario_id for scenario in bank
        ]
    incompatible = replace(expected, physical_config={"gamma": 0.3})
    with pytest.raises(ValueError, match="incompatible"):
        load_characterization(tmp_path, incompatible, allow_synthetic=True)
    with (tmp_path / "counts.npz").open("ab") as stream:
        stream.write(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        load_characterization(tmp_path, expected, allow_synthetic=True)


def test_exception_keeps_outcomes_but_blocks_incomplete_artifact(
    tmp_path: Path,
) -> None:
    bank = generate_bank(SPEC, tmp_path / "bank.json")
    expected = _expected(bank.bank_id)

    def evaluate(scenario: Scenario, _specimen: Specimen, _force: float) -> int:
        if scenario.scenario_id == bank.scenarios[1].scenario_id:
            raise RuntimeError("simulator error")
        return 1

    with pytest.raises(RuntimeError, match="simulator error"):
        characterize(bank, expected, evaluate, tmp_path, {}, lambda: None)
    manifest = json.loads((tmp_path / "characterization.json").read_text())
    assert manifest["status"] == "incomplete"
    with np.load(tmp_path / "counts.npz", allow_pickle=False) as data:
        assert data["completed_trials"].sum() == data["failures"].sum() == 1
        assert data["probabilities"][0, 0, 0] == 1
        assert np.isnan(data["probabilities"][0, 0, 1])
    with pytest.raises(ValueError, match="Incomplete"):
        load_characterization(tmp_path, expected, allow_synthetic=True)


def test_invalid_grid_and_population() -> None:
    with pytest.raises(ValueError, match="increasing"):
        Grid((100, 100), (0.1,), (1,))
    with pytest.raises(ValueError, match="density"):
        replace(POPULATION, density=replace(POPULATION.density, low=0))


def test_configured_characterization_reuses_a_persisted_bank(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from adaptive_grasping import bootstrap

    def reject_simulator(_: Path) -> None:
        pytest.fail("Synthetic characterization initialized MuJoCo")

    monkeypatch.setattr(bootstrap, "create_application", reject_simulator)
    bank_path = tmp_path / "bank.json"
    bank = generate_bank(SPEC, bank_path)
    config = json.loads(Path("configs/characterization-smoke.json").read_text())
    for key in ("population", "namespace", "count"):
        del config[key]
    config.update(scenario_bank=bank_path.name, seed=SPEC.seed)
    config_path = tmp_path / "reused.json"
    config_path.write_text(json.dumps(config))
    assert bootstrap.execute(config_path, tmp_path) == 0
    (run,) = (tmp_path / config["experiment"]).iterdir()
    manifest = json.loads((run / "characterization.json").read_text())
    assert manifest["compatibility"]["bank_id"] == bank.bank_id
    assert manifest["compatibility"]["synthetic"] is True
    assert (run / "lookup-smoke.json").is_file()
    assert not (run / "scenario-bank.json").exists()


def test_synthetic_bank_cannot_be_published_as_research(tmp_path: Path) -> None:
    bank = generate_bank(SPEC, tmp_path / "bank.json")
    with pytest.raises(ValueError, match="synthetic scenario bank"):
        characterize(
            bank,
            replace(_expected(bank.bank_id), synthetic=False),
            lambda *_: 0,
            tmp_path,
            {},
            lambda: None,
        )
    assert not (tmp_path / "characterization.json").exists()


@pytest.mark.parametrize(
    "field", ["completed_trials", "failures", "probabilities", "broken_archive"]
)
def test_loader_rejects_inconsistent_tensors_even_with_matching_checksum(
    tmp_path: Path, field: str
) -> None:
    bank = generate_bank(SPEC, tmp_path / "bank.json")
    expected = _expected(bank.bank_id)
    characterize(bank, expected, lambda *_: 0, tmp_path, {}, lambda: None)

    path = tmp_path / "counts.npz"
    if field == "broken_archive":
        path.write_bytes(path.read_bytes()[:24])
    else:
        with np.load(path, allow_pickle=False) as data:
            arrays = dict(data)
        arrays[field][0, 0, 0] = 4
        np.savez_compressed(path, **arrays)
    manifest_path = tmp_path / "characterization.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["tensor_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="counts or probabilities|Malformed"):
        load_characterization(tmp_path, expected, allow_synthetic=True)


def test_invalid_distribution_bounds() -> None:
    for bounds in ((2, 1), (0, math.inf), (math.nan, 1), (-1e308, 1e308)):
        with pytest.raises(ValueError, match="finite|ordered"):
            Interval(*bounds)


def test_asymmetric_pose_and_mass_sampling() -> None:
    from scipy.spatial.transform import Rotation

    angles = (0.31, -0.23, 0.57)
    population = Population.parse(
        {
            "radius": [0.02, 0.03],
            "aspect_b": [0.7, 0.86],
            "aspect_c": [1.1, 1.31],
            "density": [900, 1040],
            "position": [[-0.02, -0.01], [0.03, 0.07], [0.11, 0.15]],
            "rotation_xyz": list(angles),
        }
    )
    bank = replace(SPEC, population=population)
    qx, qy, qz, qw = Rotation.from_euler("xyz", angles).as_quat()
    for index in range(bank.count):
        scenario = bank.sample(index)
        a, b, c = scenario.geometry.a, scenario.geometry.b, scenario.geometry.c
        mass = scenario.geometry.mass
        assert 0.02 <= a <= 0.03
        assert 0.7 <= b / a <= 0.86
        assert 1.1 <= c / a <= 1.31
        assert 900 <= mass / (4 * math.pi * a * b * c / 3) <= 1040
        assert scenario.geometry.inertia == pytest.approx(
            (
                mass * (b * b + c * c) / 5,
                mass * (a * a + c * c) / 5,
                mass * (a * a + b * b) / 5,
            )
        )
        assert math.hypot(*scenario.orientation_wxyz) == pytest.approx(1, abs=1e-14)
        assert scenario.orientation_wxyz == pytest.approx((qw, qx, qy, qz), abs=1e-14)
        assert all(
            interval.low <= value <= interval.high
            for value, interval in zip(
                scenario.position, population.position, strict=True
            )
        )


def test_characterization_preserves_orphaned_artifacts(tmp_path: Path) -> None:
    bank = generate_bank(SPEC, tmp_path / "bank.json")
    counts = tmp_path / "counts.npz"
    counts.write_bytes(b"existing counts")
    with pytest.raises(FileExistsError):
        characterize(
            bank, _expected(bank.bank_id), lambda *_: 0, tmp_path, {}, lambda: None
        )
    assert counts.read_bytes() == b"existing counts"
    assert not (tmp_path / "characterization.json").exists()
    assert not (tmp_path / "trials.csv").exists()


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "flip",
        "duplicate",
        "unknown",
        "disagreement",
        "short",
        "bank",
        "manifest",
        "legacy",
    ],
)
def test_evidence_integrity(tmp_path: Path, case: str) -> None:
    from adaptive_grasping.scenarios import identity

    bank = generate_bank(SPEC, tmp_path / "input.json")
    expected = _expected(bank.bank_id)
    characterize(bank, expected, lambda *_: 0, tmp_path, {}, lambda: None)

    def read():
        return load_characterization(tmp_path, expected, allow_synthetic=True)

    assert read().failures.sum() == 0
    ledger = tmp_path / "trials.csv"
    metadata = tmp_path / "characterization.json"
    doc = json.loads(metadata.read_text())
    if case == "missing":
        ledger.unlink()
    elif case == "bank":
        path = tmp_path / "evidence-bank.json"
        payload = json.loads(path.read_text())
        payload["scenarios"][0]["position"][0] += 1
        path.write_text(json.dumps(payload))
    elif case == "manifest":
        doc["provenance"]["changed"] = True
    elif case == "legacy":
        doc["schema_version"] = 1
    else:
        rows = list(csv.reader(ledger.read_text().splitlines()))
        if case == "duplicate":
            rows[1] = rows[2]
        elif case == "unknown":
            rows[1][3] = "unknown"
        elif case == "short":
            rows.pop()
        else:
            rows[1][-1] = "1"
        with ledger.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
        if case != "flip":
            doc["ledger_sha256"] = hashlib.sha256(ledger.read_bytes()).hexdigest()
            del doc["manifest_id"]
            doc["manifest_id"] = identity(doc)
    metadata.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        read()


@pytest.mark.parametrize("n", [4, 8])
def test_injected_probabilities(tmp_path: Path, n: int) -> None:
    bank = generate_bank(replace(SPEC, count=n), tmp_path / "input.json")
    grid = Grid((100, 200), (0.2, 0.4), (1, 2))
    expected = replace(_expected(bank.bank_id), grid=grid, scenario_count=n)
    patterns = (
        [[0] * 4, [1] * 4, [0, 1, 0, 1], [1, 0, 0, 0]] * 2
        if n == 4
        else [[int(i < j) for i in range(n)] for j in range(8)]
    )

    def outcome(s: Scenario, p: Specimen, f: float) -> int:
        return patterns[
            4 * int(p.stiffness == 200) + 2 * int(p.friction == 0.4) + int(f == 2)
        ][bank.scenarios.index(s)]

    characterize(bank, expected, outcome, tmp_path, {}, lambda: None)
    result = load_characterization(tmp_path, expected, allow_synthetic=True)
    values = result.probabilities.flatten().tolist()
    print("Injected", n, values)
    assert values == ([0, 1, 0.5, 0.25] * 2 if n == 4 else [i / 8 for i in range(8)])


def test_strict_loader_rejects_missing_ledger_without_synthetic_opt_in(
    tmp_path: Path,
) -> None:
    # Exercise the strict path in a disposable test directory only.
    bank = generate_bank(
        replace(SPEC, synthetic=False), tmp_path / "scenario-bank.json"
    )
    expected = replace(_expected(bank.bank_id), synthetic=False)
    characterize(
        bank, expected, lambda *_: 0, tmp_path, {"fixture": "test-only"}, lambda: None
    )
    assert load_characterization(tmp_path, expected).failures.sum() == 0
    (tmp_path / "trials.csv").unlink()
    with pytest.raises(ValueError):
        load_characterization(tmp_path, expected)
