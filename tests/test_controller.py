"""WB1.6b numerical oracles. All terminal records are synthetic."""

import math
import subprocess
import sys
from dataclasses import replace
from runpy import run_path

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import norm

from adaptive_grasping.controller import (
    Branch,
    Vectors,
    cells,
    execute,
    posteriors,
    scores,
    terminal_rate,
)
from adaptive_grasping.reduced import Gaussian, Station
from adaptive_grasping.scenarios import identity
from adaptive_grasping.simulation.cradle import clearance, compression
from adaptive_grasping.transport import Transport

f = run_path("experiments/policy16.py")
N, T = f["N"], f["T"]


@pytest.fixture(scope="module")
def pair():
    return f["fixture"]()


def test_c4_o6():
    for z in (0.05, math.nextafter(0.05, 1), 0.185):
        assert clearance(z, 0.05) == pytest.approx(0.0088, abs=1e-15)
    for z in (math.nextafter(0.05, 0), 0.186, math.nan):
        with pytest.raises(ValueError):
            clearance(z, 0.05)
    with pytest.raises(ValueError):
        clearance(0.05, 0.041)
    assert compression(0.062, 0.012, 0.051) == pytest.approx(0.001, abs=1e-15)
    assert compression(0.068, 0.018, 0.051) == pytest.approx(0.001, abs=1e-15)


def test_g1(pair):
    p, s = pair
    bank = replace(f["bank"], count=128)
    items = [
        Station(p.terminal.prior, bank, i, p.model, f["W"], 0.65, 0.5, 2).item
        for i in range(128)
    ]
    assert all(
        x.scenario.geometry == s.observed.geometry and x.scenario == bank.sample(i)
        for i, x in enumerate(items)
    )
    assert len({x.scenario.scenario_id for x in items}) == 128
    assert len({x.stiffness for x in items}) == len({x.friction for x in items}) == 2
    d = [x.initial.damage for x in items]
    assert len(set(d)) == 128
    assert np.corrcoef(d, [x.stiffness for x in items])[0, 1] < 0


def test_v123():
    def leaf(_):
        return Vectors(np.eye(2), np.zeros((2, 2)))

    def expand(_, a):
        L = np.eye(2) if a == N else np.full((2, 2), 0.5)
        return Branch(L, 0.1, (0, 0))

    for d, ref in enumerate(([0.6, 0.4], [0.6, 0.4, 0.9, 0.5])):
        q = scores(np.array([[0.6, 0.4]]), 0, d, 1.0, leaf, (N, T), expand)[0]
        np.testing.assert_allclose(q, ref, atol=1e-14, rtol=0)


def test_v4():
    rewards = np.vstack([np.full(4, 0.5), np.eye(4)])

    def leaf(_):
        return Vectors(rewards, np.zeros_like(rewards))

    def expand(_, a):
        return Branch(np.eye(2)[[0, 0, 1, 1] if a == N else [0, 1, 0, 1]].T, 0.1, (0,))

    def exhaustive(ids, d):
        stop = max(sum(r[i] for i in ids) / len(ids) for r in rewards)
        if not d:
            return stop
        choices = [stop]
        for bit in (1, 2):
            groups = [[i for i in ids if i & bit == v] for v in (0, bit)]
            choices.append(
                sum(len(g) * exhaustive(g, d - 1) for g in groups if g) / len(ids) - 0.1
            )
        return max(choices)

    for d in range(3):
        q = scores(np.full((1, 4), 0.25), 0, d, 1.0, leaf, (N, T), expand)[0]
        assert q.max() == pytest.approx(exhaustive(range(4), d), abs=1e-14)
        if d:
            np.testing.assert_allclose(
                q[-2:], [0.4 if d == 1 else 0.8] * 2, atol=1e-14, rtol=0
            )
        assert q.argmax() == (5 if d == 2 else 0)


def test_v5():
    L = cells(np.array([[0.0], [1e6]]), Gaussian(((1.0,),)), ((0.0, 9.0),))
    assert L[2, 0] == pytest.approx(norm.sf(9), rel=1e-12, abs=0)
    assert L[0, 0] == 0.5 and L[2, 1] == 1
    idx, m, b = posteriors(np.array([0.0, 1.0]), L)
    assert idx.tolist() == [2] and m.tolist() == [1] and b.tolist() == [[0, 1]]
    a = cells(
        np.array([[0.2, 0.4], [0.0, 0.0]]),
        Gaussian(((1.0, 0.6), (0.6, 1.0))),
        ((0.3,), (0.1,)),
    )
    # Integrate the original bivariate density below a sloping boundary.
    ref = quad(
        lambda x: (
            norm.pdf(x - 0.2) * norm.cdf((0.1 + 0.6 * x - 0.4 - 0.6 * (x - 0.2)) / 0.8)
        ),
        -np.inf,
        0.3,
    )[0]
    assert a[0, 0] == pytest.approx(ref, abs=1e-12)
    prior = np.array([0.2, 0.8])
    _, m, b = posteriors(prior, a)
    assert np.all(a >= 0)
    np.testing.assert_allclose(a.sum(0), 1)
    np.testing.assert_allclose(b.sum(1), 1)
    np.testing.assert_allclose(m @ b, prior)
    np.testing.assert_allclose(m, a @ prior)


def test_v6(pair):
    p, s = pair
    q = replace(p, depth=1).decide(s)[1]
    exact = f["direct"](p, s, p.terminal.pricing)
    print("V6 exact", exact, "optimized", q, "max error", max(abs(exact - q)))
    np.testing.assert_allclose(q, exact, atol=0.002, rtol=0)
    assert q.argsort().tolist() == exact.argsort().tolist()


def test_v7():
    a = Vectors(np.array([[0.8], [0.1]]), np.array([[1.0], [3.0]]))
    b = Vectors(np.array([[0.1], [0.4]]), np.array([[5.0], [3.0]]))
    rho = terminal_rate([(0.5, np.ones(1), v) for v in (a, b)], 1.0)
    assert rho == pytest.approx(0.2, abs=1e-12)
    assert [v.utility(rho).argmax() for v in (a, b)] == [0, 1]
    with pytest.raises(ValueError):
        terminal_rate(
            [(1.0, np.ones(1), Vectors(a.reward, np.zeros_like(a.seconds)))], 0.0
        )


def test_v8(pair):
    p, s = pair

    def fresh():
        return f["station"](p.terminal.prior, 0, p.terminal.transport)

    env = fresh()
    result, actions, end = execute(env, p)
    assert env.closed and end.remaining == 1 and actions[0] == T
    with pytest.raises(ValueError):
        env.probe(N)
    manual = fresh()
    reading = manual.probe(T)
    child = p.model.update(s, T, reading)
    np.testing.assert_array_equal(end.belief.log_mass, child.belief.log_mass)
    means, _ = p.model.predict(s, T)
    L = cells(means, p.model.protocol(T).noise, p.partitions[T])
    _, _, bins = posteriors(s.belief.probabilities.ravel(), L)
    assert not any(np.array_equal(b, end.belief.probabilities.ravel()) for b in bins)
    assert np.all(end.prediction.x > 0) and np.all(end.prediction.normal > 0)
    assert p.decide(child)[0] == actions[1]
    assert len(p.decide(replace(s, remaining=0))[1]) == 3
    assert result.duration == pytest.approx(
        0.5 + 0.3 + result.terminal.terminal_duration
    )


def test_transport(pair):
    p, s = pair
    t = p.terminal.transport
    data = f["artifact"](t.grid, s.observed.geometry)
    for source in ("production", "calibration"):
        with pytest.raises(ValueError):
            Transport(data, t.grid, t.geometry, source=source, expected_digest=t.digest)
    data["records"].pop()
    for sha in (t.digest, identity(data)):
        with pytest.raises(ValueError):
            Transport(data, t.grid, t.geometry, source="synthetic", expected_digest=sha)


def test_independent():
    subprocess.run(
        [sys.executable, "experiments/policy16.py"], check=True, capture_output=True
    )


def test_o7_c5():
    from adaptive_grasping.mechanics import KelvinSLS, WorkpieceState

    step = run_path("experiments/volumetric/report16.py")["replay_step"]
    model = KelvinSLS(1000.0, 0.05, f["C"])
    s, first = step(model, WorkpieceState(), 0.6, 0.4, 0.2)
    assert first == pytest.approx(0.0005, abs=1e-15)
    s, _ = step(model, s, 0.0, 0.0, 0.1)
    _, second = step(model, s, 0.6, 0.4, 0.2)
    assert second == pytest.approx(
        0.0005 * (1 + (1 - math.exp(-1)) * math.exp(-0.5)), abs=1e-15
    )
    for a, hold, duration in ((N, 0.75, 1.13), (T, 1.25, 1.63)):
        protocol = replace(f["model"].protocol(a), hold=hold, recovery=0.38)
        assert protocol.seconds == pytest.approx(duration, abs=1e-14)


def test_compiled_guard(monkeypatch):
    from pathlib import Path

    from adaptive_grasping.simulation.cradle import Cradle

    monkeypatch.syspath_prepend(str(Path.cwd()))
    monkeypatch.syspath_prepend(str(Path("experiments/volumetric").resolve()))
    from experiments.volumetric.cradle16 import CFG
    from experiments.volumetric.hardening import build

    model, data, *_ = build(
        None, "guard", external_bonds=True, weighted=True, cradle=CFG, height=0.0225
    )
    guard = Cradle(model)
    guard.command(data, 0.0, 0.05, 0.06)
    guard.monitor(data)
    before = data.ctrl.copy()
    with pytest.raises(ValueError):
        guard.command(data, 0.0, np.nextafter(0.05, 0.0), 0.06)
    np.testing.assert_array_equal(before, data.ctrl)
    assert guard.minimum == pytest.approx(0.0088, abs=1e-14)
    centers = abs(np.diff(data.geom_xpos[list(guard.jaws), 1])[0])
    assert centers - 0.012 == pytest.approx(sum(data.qpos[2:4]), abs=1e-14)


def test_population_fractional_terminal_adaptive_and_multi_state():
    from adaptive_grasping.controller import population_fractional_rate

    terminal, terminal_residual = population_fractional_rate(
        [(1.0, lambda rho: 0.40 - rho * 2.00)],
        0.50,
    )
    assert terminal == pytest.approx(0.16, abs=1e-12)
    assert terminal_residual(terminal) == pytest.approx(0.0, abs=1e-12)

    adaptive, adaptive_residual = population_fractional_rate(
        [(1.0, lambda rho: 0.80 - rho * 3.00)],
        0.0,
    )
    assert adaptive == pytest.approx(0.80 / 3.00, abs=1e-12)
    assert adaptive_residual(adaptive) == pytest.approx(0.0, abs=1e-12)

    delayed, delayed_residual = population_fractional_rate(
        [(1.0, lambda rho: max(0.40 - rho * 2.50, 0.80 - rho * 5.50))],
        0.0,
    )
    assert delayed == pytest.approx(0.16, abs=1e-12)
    assert delayed_residual(delayed) == pytest.approx(0.0, abs=1e-12)

    population, population_residual = population_fractional_rate(
        [
            (0.25, lambda rho: 0.40 - rho * 2.50),
            (0.75, lambda rho: 0.80 - rho * 3.00),
        ],
        0.50,
    )
    assert population_residual(population) == pytest.approx(0.0, abs=1e-12)
    individual = [
        population_fractional_rate([(1.0, lambda rho, x=x, t=t: x - rho * t)], 0.0)[0]
        for x, t in ((0.40, 2.50), (0.80, 3.00))
    ]
    assert population != pytest.approx(sum(individual) / 2)


def test_population_fractional_root_bracket_safeguard():
    from adaptive_grasping.controller import population_fractional_rate

    with pytest.raises(ArithmeticError, match="Unable to bracket"):
        population_fractional_rate([(1.0, lambda rho: 1.0)], 0.0)
