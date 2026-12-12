"""Configuration for the explicitly synthetic Phase 2 experiments."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from adaptive_grasping.characterization import Grid
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    WorkpieceState,
    advance_exposure,
)
from adaptive_grasping.scenarios import NAMESPACES, BankSpec, Namespace, Population

SCENARIO_SMOKE = "scenario-smoke-synthetic"
CHARACTERIZATION_SMOKE = "characterization-smoke-synthetic"


@dataclass(frozen=True)
class ScenarioConfig:
    experiment: str
    seed: int
    bank: BankSpec


@dataclass(frozen=True)
class CharacterizationConfig:
    experiment: str
    seed: int
    bank: BankSpec | None
    scenario_bank: Path | None
    grid: Grid
    constitutive: ConstitutiveParameters
    initial_state: WorkpieceState
    damage_model: str


def parse_scientific(
    data: dict[str, Any], path: Path
) -> ScenarioConfig | CharacterizationConfig:
    experiment = data["experiment"]
    bank_keys = {"population", "namespace", "count"}
    common = {"experiment", "seed"}
    extra = {"grid", "constitutive", "initial_state"}
    keys = set(data)
    reused = experiment == CHARACTERIZATION_SMOKE and "scenario_bank" in data
    required = common | ({"scenario_bank"} if reused else bank_keys)
    if experiment == CHARACTERIZATION_SMOKE:
        required |= extra - {"initial_state"}
    allowed = required | (
        {"initial_state"} if experiment == CHARACTERIZATION_SMOKE else set()
    )
    if required - keys or keys - allowed:
        raise ValueError(
            f"Missing fields {sorted(required - keys)}, unknown fields {sorted(keys - allowed)}"
        )
    seed = data["seed"]
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    bank = None
    bank_path = None
    if reused:
        if not isinstance(data["scenario_bank"], str) or not data["scenario_bank"]:
            raise ValueError("scenario_bank must be a nonempty path")
        bank_path = (path.resolve().parent / data["scenario_bank"]).resolve()
        if not bank_path.is_file():
            raise ValueError(f"Scenario bank not found: {bank_path}")
    else:
        namespace = data["namespace"]
        if not isinstance(namespace, str) or namespace not in NAMESPACES:
            raise ValueError("Unknown scenario namespace")
        if experiment == CHARACTERIZATION_SMOKE and namespace != "characterization":
            raise ValueError("Characterization requires the characterization namespace")
        bank = BankSpec(
            Population.parse(data["population"]),
            cast(Namespace, namespace),
            seed,
            data["count"],
            synthetic=True,
        )
    if experiment == SCENARIO_SMOKE:
        assert bank is not None
        return ScenarioConfig(experiment, seed, bank)
    axes = data["grid"]
    if (
        not isinstance(axes, dict)
        or set(axes) != {"stiffness", "friction", "force"}
        or any(not isinstance(axis, list) for axis in axes.values())
    ):
        raise ValueError("grid requires stiffness, friction and force arrays")
    coefficients = data["constitutive"]
    initial = data.get("initial_state", {})
    if not isinstance(coefficients, dict) or not isinstance(initial, dict):
        raise TypeError("Expected coefficient and initial state objects")
    extended = "eta" in coefficients
    allowed_state = {"x", "damage"}
    if extended:
        allowed_state.update({"normal_exposure", "abrasion_exposure"})
    if (
        set(initial) - allowed_state
        or set(coefficients) - {"gamma", "tau", "beta", "p", "epsilon_ref", "eta"}
        or not {"gamma", "tau", "beta", "p", "epsilon_ref"} <= set(coefficients)
    ):
        raise ValueError("Invalid damage model fields")
    params = ConstitutiveParameters(**coefficients)
    state = advance_exposure(
        WorkpieceState(initial.get("x", 0.0), initial.get("damage", 0.0)),
        params,
        normal=initial.get("normal_exposure", 0.0),
        abrasion=initial.get("abrasion_exposure", 0.0),
    )
    return CharacterizationConfig(
        experiment,
        seed,
        bank,
        bank_path,
        Grid(tuple(axes["stiffness"]), tuple(axes["friction"]), tuple(axes["force"])),
        params,
        state,
        "normal-and-abrasion-v1" if extended else "legacy-normal-only",
    )
