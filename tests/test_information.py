"""WB1.5b. Synthetic checks only. Run pytest -s for numerical evidence."""

import json
import math
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from adaptive_grasping.characterization import Grid
from adaptive_grasping.decision import Evidence, Grasp, Pricing, continuation
from adaptive_grasping.economics import (
    Cycle,
    Outcome,
    Terminal,
    divert_all,
    expected_terminal,
    realize,
    summarize,
)
from adaptive_grasping.incoming import DamageMarginal, Prior, Tiers, ValueTable, arrival
from adaptive_grasping.information import (
    Belief,
    ImpossibleObservation,
    Information,
    Prediction,
    Probe,
    ProbeKind,
    Segment,
    keys,
    transition,
)
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)
from adaptive_grasping.scenarios import BankSpec, Population

G = Grid((500.0, 1000.0), (0.2, 0.4), (1.0,))
P = Prior(G, ((0.1, 0.2), (0.3, 0.4)), DamageMarginal(0, 0.4, 1, 1), 0)
W = Tiers(1, 0.2, 0.4, 0.6, 0.6, 0.2, 0.05)
C = ConstitutiveParameters(1, 0.2, 1, 2, 0.1, 10)
PRICE = Pricing(C, W, 0.15)
NORMAL = Probe(ProbeKind.NORMAL, 1)
TRACTION = Probe(ProbeKind.TRACTION, 0.5)
BANK = BankSpec(
    Population.parse(
        json.loads(Path("configs/scenario-smoke.json").read_text())["population"]
    ),
    "evaluation",
    505,
    3,
    True,
)
ITEM = arrival(P, BANK, 0)
S = Information.initial(ITEM.observe(), 3)
Z = np.zeros((2, 2))
A = math.log(1.25)


def check(label, actual, expected, tol=1e-14):
    print(
        label,
        "actual",
        np.asarray(actual).tolist(),
        "expected",
        np.asarray(expected).tolist(),
        "max_abs_error",
        float(np.max(np.abs(np.subtract(actual, expected)))),
        "atol",
        tol,
    )
    np.testing.assert_allclose(actual, expected, atol=tol, rtol=0)


def test_e81_e82():
    for d, above, below in ((0.2, 0.6, 1), (0.4, 0.2, 0.6), (0.6, 0.05, 0.2)):
        check(
            ("E8.1", d),
            [W.value(x) for x in (math.nextafter(d, 0), d, math.nextafter(d, 1))],
            [below, above, above],
            0,
        )
    check("E8.1 endpoints", [W.value(0), W.value(1)], [1, 0.05], 0)
    for outcome, d, r in [
        (Outcome.SUCCESS, 0.2, 0.6),
        (Outcome.DIVERT, 0.2, 0.45),
        (Outcome.FAILED, 0.2, 0.45),
        (Outcome.SUCCESS, 0.6, 0.05),
        (Outcome.DIVERT, 0.6, -0.10),
        (Outcome.DROP, 0, 0.05),
    ]:
        cycle = realize(
            Terminal(outcome, 0, 0, 1), WorkpieceState(damage=d), C, W, 0.15, 0, ()
        )
        assert cycle.final
        check(
            ("E8.2", outcome, d),
            [cycle.reward, cycle.final.damage],
            [r, 1 if outcome == Outcome.DROP else d],
        )
    drop = realize(
        Terminal(Outcome.DROP, 0.2, 0.001, 1),
        WorkpieceState(0.001, 0.2, 0.3, 0.004),
        C,
        W,
        0.15,
        0,
        (),
    )
    assert drop.final
    check(
        "E8.2 diagnostic",
        [
            drop.reward,
            drop.final.damage,
            drop.final.normal_exposure,
            drop.final.abrasion_exposure,
        ],
        [0.05, 1, 0.5, 0.005],
    )
    check("baseline", divert_all([W.value(1)], 0.15, 0.2, 0.8).rate, -0.1)
    edge = replace(W, d3=1)
    check(
        "E8.3 boundary",
        [edge.precompute(P, 500, 16)(1000), edge.value(1), W.expected(P, 500, 1000)],
        [0.2, 0.05, 0.05],
    )


def test_e85_e86():
    rows = (
        Terminal(Outcome.SUCCESS, -math.log(0.7), 0, 1),
        Terminal(Outcome.FAILED, -math.log(0.5), 0, 2),
        Terminal(Outcome.DROP, 0, 0, 3),
    )
    cycles = [realize(t, WorkpieceState(), C, W, 0.15, 0, ()) for t in rows]
    check("E8.5 records", [c.reward for c in cycles], [0.6, 0.05, 0.05])
    summary = summarize(cycles)
    key = (500.0, 0.2)
    expected = expected_terminal(
        {key: 1},
        {key: rows},
        {key: 0},
        W,
        beta=1,
        eta=10,
        cost=0.15,
        prior=None,
        known_initial=0,
    )
    check(
        "E8.5 realized and expected",
        [summary.reward / 3, summary.seconds / 3, *expected],
        [0.7 / 3, 2, 0.7 / 3, 2],
    )
    narrow = replace(P, damage=DamageMarginal(0.01, 0.02, 1, 1))
    check(
        "E8.5 marginalized",
        expected_terminal(
            {key: 1}, {key: rows}, {key: 0}, W, beta=1, eta=10, cost=0.15, prior=narrow
        ),
        expected,
    )
    cycles = [
        Cycle(Terminal(Outcome.SUCCESS, 0, 0, t), r, 0, 0, ())
        for r, t in ((0.8, 2), (0.4, 4))
    ]
    check("E8.6", summarize(cycles).rate, 0.2)


def test_b0():
    other = replace(
        ITEM, stiffness=999, friction=0.99, initial=WorkpieceState(0.01, 0.9, 0.2, 0.3)
    )
    assert ITEM.initial.damage > 0
    for a in (ITEM, other):
        s = Information.initial(a.observe(), 3)
        assert s.observed == S.observed and s.remaining == 3
        check("B0", s.belief.probabilities, P.joint)
        check(
            "B0 relaxed",
            [s.prediction.x, s.prediction.normal, s.prediction.abrasion],
            [Z, Z, Z],
            0,
        )
    with pytest.raises(TypeError):
        Information.initial(ITEM, 2)  # pyright: ignore[reportArgumentType]
    grid = replace(G, friction=(0.2, 0.4, 0.6))
    p = np.array([[0.1, 0.2, 0.1], [0.15, 0.25, 0.2]])
    b = Belief.from_probabilities(grid, p)
    check("B0.1", b.probabilities, p)
    assert list(keys(grid)) == [
        (500, 0.2),
        (500, 0.4),
        (500, 0.6),
        (1000, 0.2),
        (1000, 0.4),
        (1000, 0.6),
    ]
    with pytest.raises(ValueError):
        Belief.from_probabilities(grid, p.T)
    with pytest.raises(ValueError):
        b.update(replace(grid, stiffness=(500.0, 999.0)), p)


def test_b1_to_b6():
    g = Grid((1.0, 2.0, 3.0), (0.2,), (1.0,))
    p = np.array([[0.2], [0.3], [0.5]])
    b = Belief.from_probabilities(g, p)
    l = np.array([[0.5], [0.2], [0.1]])
    m = np.array([[0.2], [0.8], [0.4]])
    first = b.update(g, np.log(l))
    check("B1", first.probabilities.ravel(), np.array([10, 6, 5]) / 21)
    check("B1 arithmetic", first.probabilities, p * l / (p * l).sum())
    check("B2", b.update(g, np.log(np.full_like(p, 0.4))).probabilities, p)
    for result in (first.update(g, np.log(m)), b.update(g, np.log(l * m))):
        check("B3", result.probabilities.ravel(), np.array([5, 12, 5]) / 22)
    ref = p * np.exp([[0], [-1], [-2]])
    check("B4", b.update(g, [[-1000], [-1001], [-1002]]).probabilities, ref / ref.sum())
    check(
        "B4 reversible underflow",
        b.update(g, [[0], [-1000], [0]]).update(g, [[0], [1000], [0]]).probabilities,
        p,
        1e-12,
    )
    zero = Belief.from_probabilities(g, [[0.6], [0], [0.4]])
    check(
        "B5",
        zero.update(g, np.log([[0.2], [100], [0.8]])).probabilities.ravel(),
        np.array([3, 0, 8]) / 11,
    )
    for prior, ell in [(b, [[-np.inf]] * 3), (zero, [[-np.inf], [1], [-np.inf]])]:
        with pytest.raises(ImpossibleObservation):
            prior.update(g, ell)
    check(
        "B6 partial",
        b.update(g, [[0], [-np.inf], [-np.inf]]).probabilities.ravel(),
        [1, 0, 0],
        0,
    )


def test_b7_to_b9():
    joint = S.belief.update(G, np.log([[0.8, 0.4], [0.2, 0.6]])).probabilities
    check("B7", joint, np.array([[4, 4], [3, 12]]) / 23)
    check(
        "B7 marginals", [joint.sum(1), joint.sum(0)], np.array([[8, 15], [7, 16]]) / 23
    )
    k = S.belief.update(G, np.log([[0.8, 0.8], [0.2, 0.2]])).probabilities
    check("B8", k, np.array([[4, 8], [3, 4]]) / 19)
    check(
        "B8 conditional", k / k.sum(1, keepdims=True), [[1 / 3, 2 / 3], [3 / 7, 4 / 7]]
    )
    check(
        "friction",
        S.belief.update(G, np.log([[0.8, 0.2], [0.8, 0.2]])).probabilities,
        np.array([[2, 1], [6, 2]]) / 11,
    )
    for p in (Z, Z + 1, [[1, -1], [1, 0]], Z + np.nan, Z + np.inf):
        with pytest.raises(ValueError):
            Belief.from_probabilities(G, p)
    for ell in (Z + np.nan, Z + np.inf, [1, 2], [[1, 2]]):
        with pytest.raises(ValueError):
            S.belief.update(G, ell)
    with pytest.raises(ValueError):
        replace(G, stiffness=())


def supplied(s, action, y, h):
    history = {
        key: (Segment(action.force, h, 0.001 if key[1] == 0.2 else 0.002),)
        for key in keys(G)
    }
    return s.prediction.propagate(history, h, 0.05, C)


def likelihood(s, action, y, h):
    return G, np.log(y)


def test_m1_to_m4():
    def advance(pred, segments):
        return pred.propagate(
            {key: segments for key in keys(G)},
            sum(s.duration for s in segments),
            0.05,
            C,
        )

    load = Segment(1, 0.2, 0.001)
    free = Segment(0, 0.2, 0)
    last = Segment(0.5, 0.2, 0.002)
    first = advance(S.prediction, (load,))
    check("M1 x", first.x[:, 0], [0.001264241117657, 0.000632120558829], 1e-15)
    check(
        "M1 delta",
        first.x[:, 0] + [0.002, 0.001],
        [0.003264241117657, 0.001632120558829],
        1e-15,
    )
    for i, k in enumerate(G.stiffness):
        check("M1 normal", first.normal[i, 0], reference(k, [1])[1])
    assert first.normal[0, 0] > first.normal[1, 0]
    recovered = advance(Prediction(G, Z + 0.002, Z + 0.3, Z + 0.004), (free,))
    check(
        "M2",
        [recovered.x, recovered.normal, recovered.abrasion],
        [Z + 0.002 / math.e, Z + 0.3, Z + 0.004],
    )
    full = advance(S.prediction, (load, free, last))
    s = S
    for segment in (load, free, last):
        s = transition(
            s,
            NORMAL,
            [[1, 1], [1, 1]],
            0.2,
            likelihood,
            lambda state, a, y, h, segment=segment: advance(
                state.prediction, (segment,)
            ),
        )
    for i, k in enumerate(G.stiffness):
        x, n = reference(k, [1, 0, 0.5])
        for pred in (full, s.prediction):
            check(
                ("M3", k),
                [pred.x[i], pred.normal[i], pred.abrasion[i]],
                [[x, x], [n, n], [0.003, 0.003]],
            )
    next_pred = supplied(replace(S, prediction=first), NORMAL, None, 0.2)
    check("M4", next_pred.abrasion, [[0.002, 0.003]] * 2)
    check("M4 prior", first.abrasion, Z + 0.001, 0)
    check("M4 normal", next_pred.x[:, 0], next_pred.x[:, 1], 0)


def reference(k, forces):
    # Independent integral of (a+b exp(-t/tau))^2, h=tau=.2.
    x = n = 0.0
    decay = math.exp(-1)
    for f in forces:
        if f:
            a, b = 2 * f / k, x - f / k
            n += (
                0.2
                * (a * a + 2 * a * b * (1 - decay) + b * b * (1 - decay**2) / 2)
                / 0.005**2
            )
        x = f / k + (x - f / k) * decay
    return x, n


def test_m5_to_m7():
    for a, w in [(Z, 0.8), (Z + A, 0.45)]:
        check("M5", PRICE.residual(replace(S, prediction=Prediction(G, Z, a, Z))), w)
    p = replace(P, joint=((0.5, 0), (0, 0.5)))
    s = Information.initial(replace(S.observed, prior=p), 2)
    s = replace(s, prediction=Prediction(G, Z, np.array([[0, 0], [A, A]]), Z))
    check("M6", PRICE.residual(s), 0.625)
    assert abs(W.expected(p, 500, A / 2) - 0.625) > 0.001
    history = {key: (Segment(1, 0.2, 0),) for key in keys(G)}
    for bad in (-1, math.nan, math.inf):
        for args in ((1, bad, 0), (bad, 0.1, 0), (1, 0.1, bad)):
            with pytest.raises(ValueError):
                Segment(*args)
        with pytest.raises(ValueError):
            Prediction(G, Z, Z + bad, Z)
        with pytest.raises(ValueError):
            S.prediction.propagate(history, bad, 0.05, C)
    with pytest.raises(ValueError):
        S.prediction.propagate(history, 0.1, 0.05, C)
    with pytest.raises(ValueError):
        S.prediction.propagate({}, 0.2, 0.05, C)
    with pytest.raises(ValueError):
        Prediction(G, Z[:1], Z, Z)
    with pytest.raises(ValueError):
        replace(S, prediction=Prediction(replace(G, friction=(0.1, 0.2)), Z, Z, Z))


def uniform_value(a):
    # Grade lengths cut out of [0,.4] after transformation, independent of Tiers.
    cuts = (
        [0]
        + [min(0.4, max(0, 1 - (1 - d) * math.exp(a))) for d in (0.2, 0.4, 0.6)]
        + [0.4]
    )
    return np.dot(np.diff(cuts), [1, 0.6, 0.2, 0.05]) / 0.4


def test_sequence():
    print("Synthetic environment only", ITEM)
    s = Information.initial(ITEM.observe(), 2)
    first = transition(s, NORMAL, [[0.8, 0.8], [0.2, 0.2]], 0.2, likelihood, supplied)
    branch = transition(
        s, TRACTION, [[0.8, 0.4], [0.2, 0.6]], 0.2, likelihood, supplied
    )
    second = transition(
        first, TRACTION, [[0.8, 0.4], [0.2, 0.6]], 0.2, likelihood, supplied
    )
    assert (s.remaining, first.remaining, second.remaining) == (2, 1, 0)
    check("B0.2 root", s.prediction.normal, Z, 0)
    check("B0.2 branch", branch.belief.probabilities, np.array([[4, 4], [3, 12]]) / 23)
    check("B0.2 first", first.belief.probabilities, np.array([[4, 8], [3, 4]]) / 19)
    assert not np.shares_memory(branch.prediction.x, first.prediction.x)
    assert not np.array_equal(branch.prediction.normal, first.prediction.normal)
    with pytest.raises(ValueError):
        first.prediction.normal.setflags(write=True)
    with pytest.raises(ValueError):
        second.belief.log_mass[0, 0] = 0
    with pytest.raises(ValueError):
        transition(second, NORMAL, None, 0.2, likelihood, supplied)
    with pytest.raises(ValueError):
        transition(
            first, NORMAL, [[1, 1], [1, 1]], 0.2, likelihood, lambda *args: s.prediction
        )
    weights = np.array([[16, 16], [3, 12]]) / 47
    check("integrated posterior", second.belief.probabilities, weights)
    values = []
    for idx, key in enumerate(keys(G)):
        k, mu = key
        i, j = divmod(idx, 2)
        for state, forces in ((first, [1]), (second, [1, 0.5])):
            x, n = reference(k, forces)
            work = len(forces) * (0.001 if mu == 0.2 else 0.002)
            pred = state.prediction
            check(
                ("integrated", key, forces),
                [pred.x[i, j], pred.normal[i, j], pred.abrasion[i, j]],
                [x, n, work],
            )
        values.append(reference(k, [1, 0.5])[1] + 10 * (0.002 if mu == 0.2 else 0.004))
    action = Grasp(1)
    rows = (
        Terminal(Outcome.SUCCESS, 0.1, 0, 1),
        Terminal(Outcome.FAILED, 0, 0.01, 2),
        Terminal(Outcome.DROP, 0, 0, 3),
    )
    data = Evidence(
        G, action, "fixture-v1", "test-bank", True, {key: rows for key in keys(G)}
    )

    def transport(state, grasp):
        return data

    def grasp(pricing, allow=False, bank="test-bank"):
        return pricing.grasp(
            second,
            action,
            transport,
            compatibility="fixture-v1",
            bank_id=bank,
            allow_synthetic=allow,
        )

    with pytest.raises(ValueError):
        grasp(PRICE)
    with pytest.raises(ValueError):
        grasp(PRICE, True, "wrong")
    with pytest.raises(ValueError):
        replace(data, records={(500.0, 0.2): (Terminal(Outcome.DIVERT, 0, 0, 1),)})
    d = np.dot(weights.ravel(), list(map(uniform_value, values))) - 0.15
    g = np.dot(
        weights.ravel(),
        [(2 * uniform_value(a + 0.1) - 0.15 + 0.05) / 3 for a in values],
    )
    divert = PRICE.divert(second, 0.4)
    commit = grasp(PRICE, True)
    check(
        "integrated terminal",
        [
            divert.reward,
            divert.utility(0.1),
            commit.reward,
            commit.duration,
            commit.utility(0.1),
        ],
        [d, d - 0.04, g, 2, g - 0.2],
    )
    check(
        "integrated T and net",
        [
            0.5 + 0.2 + 0.2 + commit.duration,
            commit.utility(0.1) - 0.1 * (0.5 + 0.2 + 0.2),
        ],
        [2.9, g - 0.29],
    )
    table = replace(PRICE, table=ValueTable(P, W, 256))
    check(
        "lookup",
        [table.divert(second, 0.4).reward, grasp(table, True).reward],
        [d, g],
        1e-4,
    )
    with pytest.raises(ValueError):
        replace(PRICE, table=ValueTable(replace(P, r=-1), W, 8)).residual(second)

    def kernel(state, action, callback):
        return 0.25 * callback(1, 0.1) + 0.75 * callback(2, 0.3)

    def update(state, a, y, h):
        return transition(state, a, [[1, y], [1, y]], h, likelihood, supplied)

    check(
        "continuation",
        continuation(
            first,
            TRACTION,
            0.1,
            kernel,
            update,
            lambda u, r: u.belief.probabilities[0, 0],
        ),
        0.25 * (4 / 19 - 0.01) + 0.75 * (4 / 31 - 0.03),
    )


def test_fresh_interpreter():
    subprocess.run([sys.executable, "experiments/verify_information.py"], check=True)


def test_row_reuse():
    grid = replace(G, friction=(0.1, 0.2, 0.3, 0.4, 0.5))
    x = np.array([[0.001, 0.001, 0.002, 0.001, 0.001]] * 2)
    ln = np.array([[0.3, 0.3, 0.3, 0.4, 0.3]] * 2)
    ls = np.array([[0.001, 0.002, 0.003, 0.004, 0.005]] * 2)
    start = Prediction(grid, x, ln, ls)
    histories = {
        key: (
            Segment(1 if key[1] < 0.5 else 0.5, 0.1, key[1] / 100),
            Segment(0, 0.1, 0),
        )
        for key in keys(grid)
    }
    result = start.propagate(histories, 0.2, 0.05, C)
    for i, k in enumerate(grid.stiffness):
        model = KelvinSLS(k, 0.05, C)
        for j, mu in enumerate(grid.friction):
            old = WorkpieceState(x[i, j], 0.7, ln[i, j], ls[i, j])
            segment = histories[k, mu][0]
            ref = model.recover(model.at_force(old, segment.force, 0.1).state, 0.1)
            check(
                ("reuse", k, mu),
                [result.x[i, j], result.normal[i, j], result.abrasion[i, j]],
                [ref.x, ref.normal_exposure, ref.abrasion_exposure + segment.abrasion],
                0,
            )
