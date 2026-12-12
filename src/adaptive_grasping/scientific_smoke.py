"""Synthetic fixtures for verifying data plumbing without a physics evaluator."""

from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from adaptive_grasping.characterization import (
    Compatibility,
    characterize,
    load_characterization,
)
from adaptive_grasping.scenarios import (
    Scenario,
    Specimen,
    generate_bank,
    identity,
    load_bank,
    write_json,
)
from adaptive_grasping.scientific_config import CharacterizationConfig, ScenarioConfig


def synthetic_outcome(scenario: Scenario, specimen: Specimen, force: float) -> int:
    """Arbitrary hash parity for plumbing tests; has no physical meaning."""
    value = identity(
        [scenario.scenario_id, specimen.stiffness, specimen.friction, force]
    )
    return int(value[-1], 16) % 2


def run_scientific_smoke(
    config: ScenarioConfig | CharacterizationConfig,
    destination: Path,
    provenance: dict[str, Any],
    check_interrupted: Callable[[], None],
) -> None:
    if config.bank is not None:
        bank = generate_bank(
            config.bank, destination / "scenario-bank.json", check_interrupted
        )
    else:
        assert (
            isinstance(config, CharacterizationConfig)
            and config.scenario_bank is not None
        )
        bank = load_bank(config.scenario_bank)
        if bank.metadata["seed"] != config.seed:
            raise ValueError("Configured seed does not match persisted scenario bank")
    provenance["scenario_bank_id"] = bank.bank_id
    if isinstance(config, ScenarioConfig):
        return
    expected = Compatibility(
        grid=config.grid,
        bank_id=bank.bank_id,
        scenario_count=len(bank.scenarios),
        physical_config={
            "damage_model": config.damage_model,
            "constitutive": asdict(config.constitutive),
            "initial_state": asdict(config.initial_state),
        },
        protocol_id="synthetic-full-factorial-common-scenarios-v1",
        outcome_id="synthetic-hash-parity-not-handling-failure-v1",
        evaluator_id="synthetic-hash-parity-v1",
        synthetic=True,
    )
    characterize(
        bank,
        expected,
        synthetic_outcome,
        destination,
        {
            key: provenance[key]
            for key in ("git_revision", "git_dirty", "image_id", "runtime")
        }
        | {"simulator": "none"},
        check_interrupted,
    )
    artifact = load_characterization(destination, expected, allow_synthetic=True)
    stiffness, friction, force = (
        config.grid.stiffness[0],
        config.grid.friction[0],
        config.grid.force[0],
    )
    write_json(
        destination / "lookup-smoke.json",
        {
            "synthetic": True,
            "stiffness": stiffness,
            "friction": friction,
            "force": force,
            "probability": artifact.probability(stiffness, friction, force),
        },
    )
