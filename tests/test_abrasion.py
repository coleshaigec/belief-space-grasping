"""WB1.2 SI analytical cases, all calibration inputs synthetic."""

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
    advance_exposure,
    eta_from_energy,
    frictional_power,
    symmetric_sliding_work,
)
from adaptive_grasping.scenarios import identity
from adaptive_grasping.scientific_config import CharacterizationConfig, parse_scientific

P = ConstitutiveParameters(1, 0.2, 0.5, 2, 0.05, 100)
S = WorkpieceState()
N = (1.0, 0.0, 0.0)
C = ((2.0, -0.4, 0.0), (0.02, 0.01, 0.0), N)


def check(actual, expected):
    print(
        "observed",
        actual,
        "expected",
        expected,
        "absolute difference",
        abs(actual - expected),
    )
    assert abs(actual - expected) <= 1e-12


def test_a1_normal():
    for eta in [0, 100]:
        m = KelvinSLS(1000, 0.05, replace(P, eta=eta))
        s = S
        for i in range(1, 11):
            r = m.at_compression(s, 0.002, 0.02)
            s = r.state
            t = 0.02 * i
            assert advance_exposure(s, m.parameters, abrasion=0) == s
            check(s.x, 0.001 * (1 - math.exp(-10 * t)))
            check(r.force, 1 + math.exp(-10 * t))
            check(s.normal_exposure, t * 0.8**2)
            check(s.damage, 1 - math.exp(-0.5 * t * 0.8**2))
        if not eta:
            updated = advance_exposure(s, m.parameters, abrasion=0.02)
            assert updated.damage == s.damage and updated.abrasion_exposure == 0.02


def test_a2_abrasion():
    s = advance_exposure(WorkpieceState(0.001), replace(P, beta=0), abrasion=0.01)
    check(s.damage, 1 - math.exp(-1))
    assert s.x == 0.001 and s.normal_exposure == 0
    assert (
        KelvinSLS(1000, 0.05, replace(P, beta=0))
        .at_force(S, 2, 0.2)
        .state.normal_exposure
        > 0
    )


def test_a3_a4_combined_and_partition():
    for intervals in [
        [(0.4, 0.003)],
        [(0.04, 0.0003)] * 10,
        [(0.4, 0), (0, 0.003)],
        [(0, 0.003), (0.4, 0)],
    ]:
        s = WorkpieceState(damage=0.2)
        for seconds, joules in intervals:
            s = advance_exposure(s, P, normal=seconds, abrasion=joules)
        check(s.damage, 1 - 0.8 * math.exp(-0.5))
        check(s.normal_exposure, 0.4)
        check(s.abrasion_exposure, 0.003)


def test_a5_a6_projection_and_reversal():
    f, v, n = C
    rev = ((2.0, 0.4, 0.0), (0.02, -0.01, 0.0), n)
    for contacts, w in [
        ([C], 0.004),
        ([C, C], 0.008),
        ([rev], 0.004),
        ([(f, (0.02, 0.0, 0.0), n)], 0.0),
        ([(rev[0], v, n)], 0.0),
        ([C, (rev[0], v, n)], 0.004),
    ]:
        check(frictional_power(contacts), w)


def test_a7_sliding():
    contacts = [
        ((1.0, -0.4, 0.0), (0.0, 0.01, 0.0), N),
        ((-1.0, -0.4, 0.0), (0.0, 0.01, 0.0), (-1.0, 0.0, 0.0)),
    ]
    state = S
    for _ in range(300):
        state = advance_exposure(state, P, abrasion=0.001 * frictional_power(contacts))
    check(state.abrasion_exposure, 0.0024)
    check(symmetric_sliding_work(0.4, 1, 0.003), state.abrasion_exposure)


def test_a8_recovery():
    model = KelvinSLS(1000, 0.05, P)
    s = WorkpieceState(0.002, 0.4, 0.1, 0.001)
    r = model.recover(s, 0.2)
    check(r.x, 0.002 * math.exp(-1))
    assert r == replace(s, x=r.x)
    check(model.at_compression(r, 0.002, 0).force, 2 - 1000 * r.x)


def test_a9_energy():
    eta = eta_from_energy(0.05)
    check(eta, 13.862943611198906)
    check(advance_exposure(S, replace(P, eta=eta), abrasion=0.05).damage, 0.5)


def test_a10_domain():
    for value in [-1, math.nan, math.inf]:
        with pytest.raises(ValueError):
            replace(P, eta=value)
        with pytest.raises(ValueError):
            advance_exposure(S, P, normal=value)
        with pytest.raises(ValueError):
            advance_exposure(S, P, abrasion=value)
        with pytest.raises(ValueError):
            WorkpieceState(damage=value)
        with pytest.raises(ValueError):
            eta_from_energy(value)
    for data in [
        ((math.inf, 0, 0), C[1], N),
        (C[0], (0, math.nan, 0), N),
        (C[0], C[1], (0, 0, 0)),
        (C[0], C[1], (1, 1, 0)),
        (C[0], C[1], (0, math.nan, 0)),
    ]:
        with pytest.raises(ValueError):
            frictional_power([data])
    with pytest.raises(ValueError):
        eta_from_energy(0)
    assert advance_exposure(S, P, abrasion=1e308).damage == 1
    full = advance_exposure(WorkpieceState(damage=1), P, normal=1, abrasion=1)
    assert full.damage == full.normal_exposure == full.abrasion_exposure == 1
    assert KelvinSLS(1000, 0.05, P).at_force(full, 2, 0).state == full


def test_a10_compatibility(tmp_path):
    from adaptive_grasping import bootstrap

    data = json.loads(Path("configs/characterization-smoke.json").read_text())
    config = tmp_path / "config.json"
    ids = []
    for eta in (None, 0, 100, 200):
        if eta is not None:
            data["constitutive"]["eta"] = eta
        config.write_text(json.dumps(data))
        out = tmp_path / str(eta)
        assert bootstrap.execute(config, out) == 0
        doc = json.loads(next(out.rglob("characterization.json")).read_text())
        physical = doc["compatibility"]["physical_config"]
        assert physical["constitutive"]["eta"] == (eta or 0)
        assert physical["damage_model"] == (
            "legacy-normal-only" if eta is None else "normal-and-abrasion-v1"
        )
        assert identity(doc["compatibility"]) == doc["compatibility_id"]
        ids.append(doc["compatibility_id"])
    assert len(set(ids)) == 4
    data["constitutive"]["eta"] = 100
    data["initial_state"] = {
        "damage": 0.2,
        "normal_exposure": 0.4,
        "abrasion_exposure": 0.003,
    }
    data["constitutive"]["beta"] = 0.5
    result = parse_scientific(data, config)
    assert isinstance(result, CharacterizationConfig)
    check(result.initial_state.damage, 0.5147754722298932)
    data["initial_state"]["current_damage"] = 0
    with pytest.raises(ValueError):
        parse_scientific(data, config)
    del data["initial_state"]["current_damage"], data["constitutive"]["eta"]
    with pytest.raises(ValueError):
        parse_scientific(data, config)
