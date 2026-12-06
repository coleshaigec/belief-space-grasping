import math
from dataclasses import replace

import pytest

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)

PARAMS = ConstitutiveParameters(gamma=0.5, tau=2, beta=0.3, p=2, epsilon_ref=0.1)
MODEL = KelvinSLS(100, 0.08, PARAMS)


def test_constant_force_creep_and_analytical_damage_integral() -> None:
    duration = 3.0
    force = 1.2
    initial = WorkpieceState(0.001, 0.12)
    elastic = force / MODEL.stiffness
    asymptote = PARAMS.gamma * elastic
    response = MODEL.at_force(initial, force, duration)
    decay = math.exp(-duration / PARAMS.tau)
    x = asymptote + (initial.x - asymptote) * decay
    assert response.force == force
    assert response.state.x == pytest.approx(x)
    assert response.nominal_compression == pytest.approx(elastic + x)
    # (A + B e^-t/tau)^2 integrates to three elementary terms.
    a, b = elastic + asymptote, initial.x - asymptote
    integral = (
        a * a * duration
        + 2 * a * b * PARAMS.tau * (1 - decay)
        + b * b * PARAMS.tau * (1 - decay**2) / 2
    ) / (MODEL.unloaded_diameter * PARAMS.epsilon_ref) ** 2
    expected = 1 - (1 - initial.damage) * math.exp(-PARAMS.beta * integral)
    assert response.state.damage == pytest.approx(expected, rel=1e-11)


def test_constant_compression_relaxation_and_damage() -> None:
    delta, t = 0.012, 3.0
    initial = WorkpieceState(0, 0.2)
    result = MODEL.at_compression(initial, delta, t)
    gamma = PARAMS.gamma
    equilibrium = gamma * delta / (1 + gamma)
    expected_x = equilibrium * (1 - math.exp(-t * (1 + gamma) / PARAMS.tau))
    assert result.state.x == pytest.approx(expected_x)
    assert result.force == pytest.approx(MODEL.stiffness * (delta - expected_x))
    exposure = t * (delta / MODEL.unloaded_diameter / PARAMS.epsilon_ref) ** PARAMS.p
    assert result.state.damage == pytest.approx(
        1 - 0.8 * math.exp(-PARAMS.beta * exposure)
    )


def test_unloaded_recovery_and_unilateral_recontact() -> None:
    initial = WorkpieceState(0.008, 0.37)
    jaw = 0.004
    none = MODEL.at_compression(initial, jaw, 0.5)
    assert none.force == 0
    assert none.state == MODEL.recover(initial, 0.5)
    assert none.state.x == pytest.approx(initial.x * math.exp(-0.5 / PARAMS.tau))
    assert none.state.damage == initial.damage
    assert none.nominal_compression == jaw
    assert MODEL.at_compression(initial, -0.01, 0.5).force == 0

    contact_time = 0.8
    full = MODEL.at_compression(
        initial, jaw, PARAMS.tau * math.log(initial.x / jaw) + contact_time
    )
    active = MODEL.at_compression(
        WorkpieceState(jaw, initial.damage), jaw, contact_time
    )
    assert full.force == pytest.approx(active.force)
    assert full.state.x == pytest.approx(active.state.x)
    assert full.state.damage == pytest.approx(active.state.damage)


def test_mechanical_memory_and_hysteresis() -> None:
    delta = 0.01
    fresh = WorkpieceState()
    dwell = MODEL.at_compression(fresh, delta, 5).state
    unload_force = MODEL.at_compression(dwell, delta, 0).force
    load_force = MODEL.at_compression(fresh, delta, 0).force
    assert load_force > unload_force > 0
    # Both instantaneous ramps have slope k while in contact, and the
    # unloading ramp has a shorter contact interval due to the dwell.
    cycle_work = (load_force**2 - unload_force**2) / (2 * MODEL.stiffness)
    assert cycle_work > 0
    recovered = MODEL.recover(dwell, 0.4)
    assert 0 < recovered.x < dwell.x
    assert 0 < MODEL.at_compression(recovered, delta, 0).force < load_force


def test_gentle_repeated_compression_accumulates_bounded_damage() -> None:
    state = WorkpieceState()
    for _ in range(30):
        next_state = MODEL.at_compression(state, 0.001, 0.1).state
        assert state.damage < next_state.damage < 1
        state = MODEL.recover(next_state, 0.2)
    assert MODEL.at_compression(state, 0.01, 1e6).state.damage == 1
    assert MODEL.recover(state, 1).damage == state.damage


def test_midpoint_exposure_converges_to_force_quadrature_for_fractional_power() -> None:
    model = replace(MODEL, parameters=replace(PARAMS, p=2.7))
    duration, force = 3.0, 1.2
    initial = WorkpieceState()
    computed = model.at_force(initial, force, duration).state.damage
    elastic = force / model.stiffness

    def midpoint_damage(n: int) -> float:
        step = duration / n
        exposure = step * sum(
            (
                elastic
                * (1 + PARAMS.gamma * (1 - math.exp(-(i + 0.5) * step / PARAMS.tau)))
                / (model.unloaded_diameter * PARAMS.epsilon_ref)
            )
            ** model.parameters.p
            for i in range(n)
        )
        return -math.expm1(-PARAMS.beta * exposure)

    errors = [abs(midpoint_damage(n) - computed) for n in (16, 32, 64)]
    assert errors[0] > 3.9 * errors[1] > 3.9**2 * errors[2]
    assert errors[-1] < 2e-5


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("gamma", -1),
        ("tau", 0),
        ("beta", -0.1),
        ("p", 1),
        ("epsilon_ref", float("nan")),
    ],
)
def test_invalid_constitutive_parameters(name: str, value: float) -> None:
    with pytest.raises(ValueError, match=name):
        replace(PARAMS, **{name: value})


def test_invalid_state_model_and_controls() -> None:
    with pytest.raises(ValueError, match="damage"):
        WorkpieceState(0, 1.1)
    with pytest.raises(ValueError, match="stiffness"):
        KelvinSLS(0, 1, PARAMS)
    with pytest.raises(ValueError, match="force"):
        MODEL.at_force(WorkpieceState(), 0, 1)
    with pytest.raises(ValueError, match="duration"):
        MODEL.recover(WorkpieceState(), -1)


def test_zero_duration_changes_load_without_propagating_state() -> None:
    state = WorkpieceState(0.012, 0.3)
    assert MODEL.recover(state, 0) == state
    separated = MODEL.at_compression(state, 0.008, 0)
    assert separated.state == state
    assert separated.force == 0
    assert separated.nominal_compression == 0.008
    loaded = MODEL.at_compression(state, 0.016, 0)
    assert loaded.state == state
    assert loaded.force == pytest.approx(0.4)
    force_hold = MODEL.at_force(state, 1, 0)
    assert force_hold.state == state
    assert force_hold.nominal_compression == pytest.approx(0.022)


def test_recontact_preserves_small_positive_separation_time() -> None:
    jaw = 0.01
    x = math.nextafter(jaw, math.inf)
    separation = PARAMS.tau * math.log1p((x - jaw) / jaw)
    initial = WorkpieceState(x, 0)
    before = MODEL.at_compression(initial, jaw, separation / 2)
    assert before.state.damage == 0
    assert before.force == 0
    after = MODEL.at_compression(initial, jaw, 2 * separation)
    expected_damage = -math.expm1(
        -PARAMS.beta
        * separation
        * (jaw / MODEL.unloaded_diameter / PARAMS.epsilon_ref) ** PARAMS.p
    )
    assert after.state.damage == pytest.approx(expected_damage, rel=1e-12, abs=0)
