import json
import math
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.special import ndtr, ndtri
from scipy.stats import ks_2samp, spearmanr

from adaptive_grasping.characterization import Grid
from adaptive_grasping.incoming import DamageMarginal, Prior, Tiers, arrival, draw
from adaptive_grasping.scenarios import BankSpec, Population

C = json.loads(Path("configs/incoming-synthetic.json").read_text())
BANK = BankSpec(
    Population.parse(
        json.loads(Path("configs/scenario-smoke.json").read_text())["population"]
    ),
    C["namespace"],
    C["seed"],
    C["count"],
    True,
)
P = Prior(Grid(**C["grid"]), C["joint"], DamageMarginal(**C["damage"]), C["r"])
K = P.grid.stiffness
I = replace(P, r=0)
W = Tiers(**C["tiers"])


def test_g1_independence():
    for k in K:
        values = [I.conditional(k, z) for z in (0.1, 0.2, 0.3)]
        print("G1", k, values)
        np.testing.assert_allclose(values, [0.25, 0.5, 0.75], atol=1e-14, rtol=0)


def test_g2_g5_population():
    k, f, d = draw(P, BANK, 0, BANK.count)
    means = []
    freq = []
    for s, row in zip(K, P.joint, strict=True):
        mask = k == s
        freq.append(float(mask.mean()))
        means.append(float(d[mask].mean()))
        pairs = [(mask & (f == u)) for u in P.grid.friction]
        observed = [float(j.mean()) for j in pairs]
        ks = float(np.asarray(ks_2samp(d[pairs[0]], d[pairs[1]]))[0])
        print("G5", s, observed, "KS", ks)
        np.testing.assert_allclose(observed, row, atol=0.006, rtol=0)
        assert ks < 0.04
    quantiles = np.quantile(d, [0.1, 0.25, 0.5, 0.75, 0.9])
    print(
        "G2",
        freq,
        d.mean(),
        quantiles,
        means,
        np.corrcoef(k, d)[0, 1],
        spearmanr(k, d).statistic,
    )
    np.testing.assert_allclose(freq, P.masses, atol=0.006, rtol=0)
    assert abs(d.mean() - 0.2) < 0.002 and means[0] > means[1] > means[2]
    np.testing.assert_allclose(
        quantiles, [0.04, 0.1, 0.2, 0.3, 0.36], atol=0.003, rtol=0
    )
    k2, f2, d2 = draw(I, BANK, 0, BANK.count)
    np.testing.assert_array_equal(k, k2)
    np.testing.assert_array_equal(f, f2)
    assert not np.array_equal(d, d2) and abs(d2.mean() - 0.2) < 0.002
    alt = replace(P, joint=((0.02, 0.18), (0.25, 0.05), (0.3, 0.2)))
    np.testing.assert_allclose(draw(alt, BANK, 0, BANK.count)[2], d, atol=1e-14)


def test_g3_reconstruction():
    for p in [
        P,
        replace(P, r=-1),
        replace(P, r=-0.99999999),
        replace(P, damage=DamageMarginal(0.05, 0.35, 2, 4)),
    ]:
        for z in [0, 0.1, 0.2, 0.3, 0.4]:
            vals = [p.conditional(k, z) for k in K]
            delta = np.dot(vals, p.masses) - p.damage.cdf(z)
            print("G3", p.r, z, vals, delta)
            assert abs(delta) < 1e-8
    tail = replace(P, joint=((1e-20, 0.0), (0.5, 0.5), (1e-20, 0.0)))
    assert (
        0 < tail.conditional(100, 0.2) < 0.001
        and 0.999 < tail.conditional(300, 0.2) < 1
    )


def test_g4_g10_boundary():
    a = arrival(P, BANK, 19)
    b = arrival(P, BANK, 1)
    assert b != a == arrival(P, BANK, 19) == arrival(replace(P), replace(BANK), 19)
    assert a.scenario == BANK.sample(19)
    assert arrival(P, replace(BANK, namespace="characterization"), 19) != a
    assert a.initial.x == a.initial.normal_exposure == a.initial.abrasion_exposure == 0
    batch = draw(P, BANK, 0, 20)
    assert (a.stiffness, a.friction, a.initial.damage) == tuple(x[-1] for x in batch)
    obs = a.observe()
    print("G4", a.scenario.scenario_id, a.stiffness, a.friction, a.initial, "G10", obs)
    assert {f.name for f in fields(obs)} == {
        "geometry",
        "position",
        "orientation_wxyz",
        "prior",
    }
    assert (
        replace(
            a, stiffness=999, friction=0.9, initial=replace(a.initial, damage=0.99)
        ).observe()
        == obs
    )


def test_g6_tiers():
    for z, w in [(0, 1), (0.2, 0.6), (0.4, 0.2), (0.6, 0.05), (1, 0.05)]:
        assert W.value(z) == w
    for z, w in [(0.2, 1), (0.4, 0.6), (0.6, 0.2)]:
        assert W.value(math.nextafter(z, 0)) == w


def direct(prior, i, A):
    # Independent route: integrate payoff over incoming damage, conditioning K on Z_D.
    bounds = ndtri([0, 0.2, 0.5, 1])

    def weighted(d):
        z = ndtri(d / 0.4)
        a, b = (bounds[i : i + 2] - prior.r * z) / math.sqrt(1 - prior.r**2)
        return (
            W.value(1 - (1 - d) * math.exp(-A))
            * (ndtr(b) - ndtr(a))
            / (0.4 * prior.masses[i])
        )

    cuts = [1 - (1 - x) * math.exp(A) for x in (0.2, 0.4, 0.6)]
    return quad(
        weighted,
        0,
        0.4,
        points=[x for x in cuts if 0 < x < 0.4],
        epsabs=1e-11,
        epsrel=1e-11,
    )[0]


def test_g7_uniform():
    for A, w in [(0.0, 0.8), (math.log(1.25), 0.45)]:
        q = [I.conditional(100, 1 - (1 - d) * math.exp(A)) for d in (0.2, 0.4, 0.6)]
        expected = [0.5, 1, 1] if A == 0 else [0, 0.625, 1]
        print("E8.3 q", A, q, expected, "max error", max(abs(np.subtract(q, expected))))
        np.testing.assert_allclose(q, expected, atol=1e-14, rtol=0)
        value = W.expected(I, 100, A)
        independent = direct(I, 0, A)
        print("G7", A, value, independent)
        assert abs(value - w) < 1e-14 and abs(independent - w) < 1e-12


def test_g8_expected():
    k, _, d = draw(P, BANK, 0, BANK.count)
    for A in (0, 0.1, 0.22314355131420976, 0.4, 0.6, 0.9):
        final = 1 - (1 - d) * math.exp(-A)
        simulated = np.select(
            [final < 0.2, final < 0.4, final < 0.6], [1.0, 0.6, 0.2], 0.05
        )
        values = []
        for i, key in enumerate(K):
            v = W.expected(P, key, A)
            values.append(v)
            ref = direct(P, i, A)
            mc = simulated[k == key].mean()
            print("G8", key, A, v, ref, mc, "errors", v - ref, v - mc)
            assert 0.05 <= v <= 1 and abs(v - ref) < 1e-8 and abs(v - mc) < 0.012
        reconstructed = np.dot(values, P.masses)
        ref = W.expected(I, 100, A)
        print("E8.4 marginal", A, reconstructed, ref, "error", reconstructed - ref)
        assert abs(reconstructed - ref) < 1e-8
    for key in K:
        lookup = W.precompute(P, key, 128)
        axis = (np.arange(128) + 0.5) * (-math.log(0.4) / 128)
        exact = np.array([W.expected(P, key, float(a)) for a in axis])
        error = max(abs(exact - np.array(list(map(lookup, axis)))))
        print("G8 interpolation", key, error)
        assert np.all(np.diff(exact) <= 1e-10) and error < 0.01 and lookup(1000) == 0.05


def test_g9_invalid():
    assert W.expected(P, 100, 1000) == 0.05
    assert replace(W, d3=1).expected(P, 100, 1000) == 0.2
    for changes in [
        {"d1": 0},
        {"d3": 1.1},
        {"d2": 0.6},
        {"v2": 1.1},
        {"v3": -0.1},
        {"v2": 0.1},
        {"w0": -1},
        {"w0": 0},
        {"v4": 0},
        {"v4": 0.2},
        {"v2": 1},
        {"v2": 0.2},
        {"v4": math.nan},
        {"w0": math.inf},
    ]:
        with pytest.raises(ValueError):
            replace(W, **changes)
    for x in (-1, math.inf, math.nan):
        with pytest.raises(ValueError):
            W.expected(P, 100, x)
        with pytest.raises(ValueError):
            DamageMarginal(x, 1, 1, 1)
        with pytest.raises(ValueError):
            Grid((x,), (0.2,), (1,))
    for x in (0.01, -1.01, math.nan):
        with pytest.raises(ValueError):
            replace(P, r=x)
    for row in [(-0.1, 0.3), (0.1, 0.2), (math.nan, 0.2), (0.0, 0.0)]:
        with pytest.raises(ValueError):
            replace(P, joint=(row, *P.joint[1:]))
    with pytest.raises(ValueError):
        DamageMarginal(0, 1.1, 1, 1)
