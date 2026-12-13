import math
import subprocess
import sys

import pytest

from adaptive_grasping.characterization import Grid
from adaptive_grasping.economics import (
    Cycle,
    Outcome,
    Terminal,
    divert_all,
    expected_terminal,
    realize,
    summarize,
)
from adaptive_grasping.incoming import DamageMarginal, Prior, Tiers
from adaptive_grasping.mechanics import ConstitutiveParameters, WorkpieceState

W = Tiers(1, 0.2, 0.4, 0.6, 0.6, 0.2, 0.05)


def test_et1_et2():
    def reward(outcome, v):
        if outcome is Outcome.DROP:
            return realize(
                Terminal(outcome, 0, 0, 1),
                WorkpieceState(damage=0.3),
                ConstitutiveParameters(1, 0.2, 1, 2, 0.1),
                W,
                0.15,
                0,
                (),
            ).reward
        return Cycle(Terminal(outcome, 0, 0, 1), v, 0.15, 0, ()).reward

    assert [reward(Outcome.DIVERT, v) for v in (1, 0.6, 0.2, 0.05)] == pytest.approx(
        [0.85, 0.45, 0.05, -0.10], abs=1e-14
    )
    assert [
        reward(o, 0.6) for o in (Outcome.SUCCESS, Outcome.FAILED, Outcome.DROP)
    ] == pytest.approx([0.6, 0.45, 0.05], abs=1e-14)
    with pytest.raises(TypeError):
        Terminal("simulator error", 0, 0, 1)  # pyright: ignore[reportArgumentType]
    with pytest.raises(ValueError):
        Terminal(Outcome.DIVERT, 1, 0, 1)


def test_et3_et4():
    t = Terminal(Outcome.SUCCESS, 0, 0, 1)
    a = Cycle(t, 0.8, 0.15, 0.5, (0.2, 0.3))
    assert a.duration == 2 and summarize([a]).probe_seconds == 0.5
    for bad in (-0.1, math.nan, math.inf):
        with pytest.raises(ValueError):
            Cycle(t, 1, 0.1, 0, (bad,))
        with pytest.raises(ValueError):
            Terminal(Outcome.SUCCESS, 0, 0, bad)
        with pytest.raises(ValueError):
            Cycle(t, 1, bad, 0, ())
    with pytest.raises(ValueError):
        Cycle(Terminal(Outcome.SUCCESS, 0, 0, 0), 1, 0, 0, ())
    with pytest.raises(ValueError):
        summarize([])
    b = Cycle(t, 0.8, 0, 0, ())
    c = Cycle(Terminal(Outcome.SUCCESS, 0, 0, 3), 0.4, 0, 0, ())
    result = summarize([b, c])
    print("ET4", result, result.rate)
    assert b.duration == 1 and abs(result.rate - 0.3) < 1e-14


def test_et5():
    key = (100.0, 0.2)
    for d, out, expected in [
        (0.5, Outcome.SUCCESS, 0.6),
        (0.7, Outcome.SUCCESS, 0.525),
        (0.0, Outcome.DROP, 0.525),
    ]:
        rows = [
            Terminal(Outcome.SUCCESS, 0, 0, 1),
            Terminal(out, -math.log1p(-d), 0, 3),
        ]
        result = expected_terminal(
            {key: 1},
            {key: rows},
            {key: 0},
            W,
            beta=1,
            eta=0,
            cost=0.15,
            prior=None,
            known_initial=0,
        )
        print("ET5", d, out, result, W.value(d / 2))
        assert result == pytest.approx((expected, 2), abs=1e-14)
        if d:
            assert W.value(d / 2) == 0.6
    prior = Prior(
        Grid((100.0, 200.0), (0.2,), (1.0,)),
        ((0.5,), (0.5,)),
        DamageMarginal(0, 0.4, 1, 1),
        -0.6,
    )
    other = (200.0, 0.2)
    records = {
        key: [Terminal(Outcome.FAILED, 0.1, 0.01, 2)],
        other: [Terminal(Outcome.SUCCESS, 0, 0, 1), Terminal(Outcome.DROP, 0, 0, 3)],
    }
    r, t = expected_terminal(
        {key: 0.25, other: 0.75},
        records,
        {key: 0.05, other: 0},
        W,
        beta=0.5,
        eta=10,
        cost=0.15,
        prior=prior,
    )
    assert (
        abs(
            r
            - (
                0.25 * (W.expected(prior, 100, 0.2) - 0.15)
                + 0.375 * (W.expected(prior, 200, 0) + 0.05)
            )
        )
        < 1e-12
        and t == 2
    )


def test_et6():
    s = divert_all([1, 0.6, 0.2], 0.1, 0.5, 0.1)
    print("ET6", s, s.rate)
    assert (s.gross, s.cost, s.reward, s.seconds, s.rate) == pytest.approx(
        (1.8, 0.3, 1.5, 1.8, 5 / 6), abs=1e-14
    )
    assert s.counts[Outcome.DIVERT] == 3 and s.probes == 0


def test_et7():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
class Block:
    def find_spec(self,fullname,*args):
        if fullname.split('.')[0]=='mujoco':
            raise AssertionError(fullname)
sys.meta_path.insert(0,Block())
from adaptive_grasping.economics import divert_all
from adaptive_grasping.incoming import draw
import runpy
c=runpy.run_path('tests/test_incoming.py')
draw(c['P'],c['BANK'],0,3)
w=c['W'].expected(c['P'],100,0)
assert divert_all([w],.1,.5,.1).rate>0 and 'mujoco' not in sys.modules
print('ET7 import guard passed')
""",
        ],
        check=True,
    )


def test_joint_mean_objective_and_nonlinear_valuation():
    reward_mean = (0.80 + 0.20) / 2
    duration_mean = (2.00 + 6.00) / 2
    assert reward_mean == pytest.approx(0.50)
    assert duration_mean == pytest.approx(4.00)
    assert reward_mean / duration_mean == pytest.approx(0.125)
    assert ((0.80 / 2.00 + 0.20 / 6.00) / 2) == pytest.approx(0.21666666666666667)
    assert reward_mean - 0.10 * duration_mean == pytest.approx(0.10)

    nonlinear = Tiers(
        1.0,
        0.30,
        0.60,
        0.90,
        0.60,
        0.30,
        0.10,
    )
    assert (nonlinear.value(0.10) + nonlinear.value(0.40)) / 2 == pytest.approx(0.80)
    assert nonlinear.value((0.10 + 0.40) / 2) == pytest.approx(1.00)


def test_drop_reward_preserves_nonzero_salvage():
    tiers = Tiers(1.0, 0.30, 0.60, 0.90, 0.60, 0.30, 0.10)
    drop = realize(
        Terminal(Outcome.DROP, 0.1, 0.2, 6.0),
        WorkpieceState(damage=0.25),
        ConstitutiveParameters(1000, 0.05, 1, 2, 0.1),
        tiers,
        0.15,
        0.25,
        (),
    )
    assert drop.final is not None
    assert drop.final.damage == 1.0
    assert drop.reward == pytest.approx(0.10)


def test_invalid_records_and_belief():
    key = (100.0, 0.2)

    def evaluate(prob, rows):
        return expected_terminal(
            {key: prob},
            {key: rows},
            {key: 1000.0},
            Tiers(1, 0.2, 0.4, 1, 0.6, 0.2, 0.05),
            beta=0,
            eta=0,
            cost=0.3,
            prior=None,
            known_initial=0,
        )

    row = Terminal(Outcome.SUCCESS, 0, 0, 1)
    assert evaluate(1, [row]) == (0.2, 1.0)
    for p, records in [
        (1, []),
        (0.9, [row]),
        (1, [row, Terminal(Outcome.DIVERT, 0, 0, 1)]),
    ]:
        with pytest.raises(ValueError):
            evaluate(p, records)
