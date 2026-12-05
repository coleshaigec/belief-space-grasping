import csv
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
    failing_id = bank.scenarios[0].scenario_id

    def evaluate(scenario: Scenario, specimen: Specimen, force: float) -> int:
        assert specimen.geometry == scenario.geometry
        return int(
            force == 1
            and (specimen.stiffness == 200 or scenario.scenario_id == failing_id)
        )

    characterize(
        bank, expected, evaluate, tmp_path, {"simulator": "none"}, lambda: None
    )
    with pytest.raises(ValueError, match="synthetic"):
        load_characterization(tmp_path, expected)
    result = load_characterization(tmp_path, expected, allow_synthetic=True)
    assert result.completed_trials.tolist() == [[[3, 3]], [[3, 3]]]
    assert result.failures.tolist() == [[[1, 0]], [[3, 0]]]
    assert result.probability(100, 0.1, 1) == pytest.approx(1 / 3)
    assert result.draw(200, 0.1, 1, np.random.default_rng(1)) == 1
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
