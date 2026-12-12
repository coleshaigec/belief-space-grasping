"""Independent numerical checks of the WB1.6a synthetic fixture."""

import math
import subprocess
import sys
from dataclasses import fields, replace
from runpy import run_path

import numpy as np
import pytest
from scipy.stats import multivariate_normal

from adaptive_grasping.economics import Outcome, Terminal
from adaptive_grasping.information import Information
from adaptive_grasping.mechanics import KelvinSLS, WorkpieceState
from adaptive_grasping.reduced import Gaussian, Reading, Station, sliding_work

f = run_path("experiments/reduced16.py")
model = f["MODEL"]
station = f["station"]
N, T, G = f["N"], f["T"], f["G"]


def check(case, x, y, tol=1e-14):
    print(
        case,
        "actual",
        np.asarray(x).tolist(),
        "expected",
        np.asarray(y).tolist(),
        "max error",
        np.max(abs(np.subtract(x, y))),
        "atol",
        tol,
    )
    np.testing.assert_allclose(x, y, atol=tol, rtol=0)


def test_abrasion():
    w = sliding_work
    check("A1", w(0.3, 0.4, 0.4, 0.005, 0.005), 0.0012)
    check(
        "A2",
        [w(0.3, 0.4, 0.4, 0, 0), w(0.3, 0, 0, 0.005, 0.005), w(0.3, 0, 0, 0, 0)],
        [0, 0, 0],
        0,
    )
    check("A3", sum(w(0.3, 0.4, 0.4, d, d) for d in (0.002, 0.001, 0.002)), 0.0012)
    check(
        "A4",
        [
            w(0.6, 0.4, 0.4, 0.005, 0.005),
            w(0.3, 0.8, 0.8, 0.005, 0.005),
            w(0.3, 0.2, 0.4, 0.001, 0.003),
        ],
        [0.0024, 0.0024, 0.00042],
    )
    with pytest.raises(ValueError):
        w(0.3, -0.4, 0.4, 0.005, 0.005)
    s = Information.initial(station(0).observe(), 2)
    _, pred = model.predict(s, T)
    check("A4 grid", pred.abrasion, [[0.0012, 0.0024]] * 2)
    check("A2 normal", model.predict(s, N)[1].abrasion, np.zeros((2, 2)), 0)


def test_predictions():
    s = Information.initial(station(0).observe(), 2)
    normal, m = model.predict(s, N)
    for i, k in enumerate((500, 1000)):
        ref = KelvinSLS(k, 2 * s.observed.geometry.b, model.params).at_force(
            WorkpieceState(), 1, 0.2
        )
        check("O1", normal[i, :, 0], [ref.nominal_compression] * 2)
    old = replace(s, prediction=m)
    check(
        "O1 memory", model.predict(old, N)[0][:, :, 0] - normal[:, :, 0], m.x / math.e
    )
    means, _ = model.predict(old, T)
    check("O2 tangential", means[:, :, 1], [[0.24, 0.48]] * 2)
    check(
        "O2 compression",
        means[:, :, 0],
        m.x / math.e + np.array([[0.4 / 500], [0.4 / 1000]]) * (2 - 1 / math.e),
    )
    for action in (N, T):
        pred, _ = model.predict(old, action)
        noise = model.protocol(action).noise
        obs = tuple(pred[0, 0] + 0.00001)
        log = noise.logpdf(obs, pred)
        ref = np.array(
            [
                [
                    multivariate_normal.logpdf(obs, mean=v, cov=noise.covariance)
                    for v in row
                ]
                for row in pred
            ]
        )
        check("O3", log, ref, 1e-10)
        if action == N:
            check("O3 duplicate", log[:, 0], log[:, 1], 0)
        updated = model.update(
            old, action, Reading(obs, model.protocol(action).seconds)
        )
        direct = np.array(s.observed.prior.joint) * np.exp(ref - ref.max())
        check(
            "O3 posterior", updated.belief.probabilities, direct / direct.sum(), 1e-12
        )
    for cov in (
        (),
        ((0,),),
        ((-1,),),
        ((math.inf,),),
        ((math.nan,),),
        ((1, 0), (1, 1)),
        ((1, 1), (1, 1)),
        ((1, 2), (2, 1)),
        ((1, 1),),
    ):
        with pytest.raises(ValueError):
            Gaussian(cov)
    with pytest.raises(ValueError):
        model.update(old, T, Reading((0.001,), model.traction.seconds))
    with pytest.raises(ValueError):
        model.update(old, N, Reading((0.001,), -1))


def test_distribution():
    env = station(0)
    item = env.item
    rng = np.random.default_rng(1616)
    for action in (N, T):
        _, mean = model.actual(
            env.state,
            item.stiffness,
            item.friction,
            2 * env.observe().geometry.b,
            action,
        )
        s = Information.initial(env.observe(), 2)
        i = s.belief.grid.stiffness.index(item.stiffness)
        j = s.belief.grid.friction.index(item.friction)
        check("O4 mean agreement", mean, model.predict(s, action)[0][i, j])
        noise = model.protocol(action).noise
        draws = np.array([noise.sample(mean, rng) for _ in range(10000)])
        scale = np.sqrt(np.diag(noise.covariance))
        print("O4 sample mean and covariance", draws.mean(0), np.cov(draws.T))
        check(
            "O4 normalized mean",
            (draws.mean(0) - mean) / scale,
            np.zeros(len(mean)),
            0.05,
        )
        check(
            "O4 standardized covariance",
            np.atleast_2d(np.cov(draws.T)) / np.outer(scale, scale),
            np.asarray(noise.covariance) / np.outer(scale, scale),
            0.08,
        )


def test_cycle():
    cycle = f["cycle"]
    a = {i: cycle(i) for i in (0, 1, 2)}
    assert a == {i: cycle(i) for i in (2, 0, 1)}
    assert len({row[0] for row in a.values()}) == 3
    print("R1", a[0])
    env = station(0)
    item = env.item
    assert {v.name for v in fields(env.observe())} == {
        "geometry",
        "position",
        "orientation_wxyz",
        "prior",
    }
    assert {v.name for v in fields(Reading)} == {"seconds", "features"}
    s = Information.initial(env.observe(), 2)
    assert item.initial.damage > 0
    x = ln = ls = 0.0
    for idx, action in enumerate((N, T)):
        y = env.probe(action)
        s = model.update(s, action, y)
        elastic = action.force / item.stiffness
        a0, b = 2 * elastic, x - elastic
        ln += (
            0.2
            * (a0**2 + 2 * a0 * b * (1 - math.exp(-1)) + b * b * (1 - math.exp(-2)) / 2)
            / (0.2 * env.observe().geometry.b) ** 2
        )
        x = (elastic + b / math.e) * math.exp(-0.5)
        if idx:
            ls = 0.004 * item.friction
        check(
            "R2",
            [
                env.state.x,
                env.state.normal_exposure,
                env.state.abrasion_exposure,
                env.state.damage,
            ],
            [x, ln, ls, 1 - (1 - item.initial.damage) * math.exp(-ln - 10 * ls)],
        )
        assert item.initial == env.item.initial and s.remaining == 1 - idx
        check("R3 public features", y.features, a[0][1][idx].features, 0)
    with pytest.raises(ValueError):
        env.probe(T)

    def record(k, mu, g, memory, geometry, rng):
        assert (k, mu, g, geometry) == (
            item.stiffness,
            item.friction,
            G,
            item.scenario.geometry,
        )
        check("R2 kernel x", memory, x)
        return f["ROWS"][0]

    c = env.grasp(G, record)
    assert c.final
    check(
        "R2 final",
        [
            c.duration,
            c.final.normal_exposure,
            c.final.abrasion_exposure,
            c.final.damage,
        ],
        [
            2.1,
            ln + 0.1,
            ls + 0.001,
            1 - (1 - item.initial.damage) * math.exp(-ln - 0.1 - 10 * (ls + 0.001)),
        ],
    )
    with pytest.raises(ValueError):
        env.divert(0.5)


def test_terminals():
    for row in f["ROWS"]:
        env = station(0)
        c = env.grasp(G, lambda *_, row=row: row)
        d = (
            1
            if row.outcome is Outcome.DROP
            else 1
            - (1 - env.item.initial.damage)
            * math.exp(
                -row.incremental_normal_exposure
                - 10 * row.incremental_abrasion_exposure
            )
        )
        gross = [1, 0.6, 0.2, 0.05][sum(d >= cut for cut in (0.2, 0.4, 0.6))]
        assert c.final
        check(
            ("R4", row.outcome),
            [c.final.damage, c.reward, c.duration],
            [
                d,
                gross - (0.15 if row.outcome is Outcome.FAILED else 0),
                0.5 + row.terminal_duration,
            ],
        )
        with pytest.raises(ValueError):
            env.grasp(G, f["kernel"])
    env = station(0)
    c = env.divert(0.4)
    check("R4 divert", [c.reward, c.duration], [0.45, 0.9])

    def fail(*args):
        raise ArithmeticError("infrastructure")

    with pytest.raises(ArithmeticError):
        env = station(0)
        env.grasp(G, fail)
    with pytest.raises(ValueError):
        env.divert(0.1)
    with pytest.raises(ValueError):
        station(0).grasp(G, lambda *_: Terminal(Outcome.DIVERT, 0, 0, 1))
    with pytest.raises(ValueError):
        Station(
            f["PRIOR"],
            replace(f["BANK"], synthetic=False),
            0,
            model,
            f["W"],
            0.15,
            0.5,
            2,
        )


def test_no_simulator():
    subprocess.run([sys.executable, "experiments/reduced16.py"], check=True)
