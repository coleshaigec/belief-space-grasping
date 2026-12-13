"""Independent analytical checks for the grasp-required study."""

import importlib
import math
from pathlib import Path
from runpy import run_path

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.special import ndtr, ndtri
from scipy.stats import multivariate_normal

from adaptive_grasping.incoming import DamageMarginal, Prior, Tiers
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    WorkpieceState,
    advance_exposure,
)


@pytest.fixture
def study(monkeypatch):
    monkeypatch.syspath_prepend("experiments")
    return tuple(
        importlib.import_module(m)
        for m in ("wb111", "wb111_design", "production_experiment")
    )


def build(pe, c):
    c["intervals"] = 16
    c["calibration"]["count"] = 2
    c["evaluation"]["count"] = 4
    return pe.build_inputs(c, Path(c["transport_artifact"]))


@pytest.mark.archived_transport
def test_action_domain(study):
    _w, d, pe = study
    c = d.config("test")
    c["cost"] = 0
    for restricted in [False, True]:
        c["grasp_required"] = restricted
        i = build(pe, c)
        s = pe.initial_states(i)[0]
        a = i["probes"][0]
        for family in ("terminal", "fixed", "adaptive"):
            state = s
            if family == "fixed":
                env = pe.Station(
                    i["prior"],
                    i["evaluation_bank"],
                    0,
                    i["model"],
                    i["tiers"],
                    0,
                    4,
                    2,
                    transport=i["transport"],
                )
                state = i["model"].update(
                    pe.Information.initial(env.observe(), 2), a, env.probe(a)
                )
            policy = (
                pe.adaptive_policy if family == "adaptive" else pe.terminal_only_policy
            )(i, 0.2)
            action, q = policy.decide(state)
            print(family, restricted, action, q)
            if restricted:
                assert (
                    isinstance(action, pe.Grasp)
                    and action == policy.terminal.actions[np.argmax(q[:6])]
                )
            else:
                assert action.name == "DIVERT" and q[0] > max(q[1:])


@pytest.mark.archived_transport
def test_selection(study):
    w, d, pe = study
    rows = [
        {"sequence": x, "rho": v / 4, "evaluation": z}
        for x, v, z in [("N", 0.6, 1), ("T", 0.8, 0), ("NN", 0.8, 1)]
    ]
    assert w.select(rows)["sequence"] == "T"
    i = build(pe, d.config("test"))
    rows, winners = w.calibration(i)
    assert len({r["sequence"] for r in rows}) == 21
    assert winners[-1]["rho"] >= max(r["rho"] for r in rows) - 1e-10
    for idx, r in enumerate(winners[:3]):
        rec = w.evaluate(i, 0, pe.terminal_only_policy(i, r["rho"]), r["sequence"])
        assert rec["probe_count"] == idx
        assert [(h["kind"], h["force"]) for h in rec["history"][:-1]] == [
            (a.kind.name, a.force) for a in r["sequence"]
        ]


@pytest.mark.archived_transport
def test_time_and_commercial_isolation(study):
    w, d, pe = study
    records = []
    for t, l in [(0, 1), (1.5, 1), (0, 0.25)]:
        inputs, s = run_path("tests/test_commission.py")["fixture"](0.5)
        inputs["noncontact"] = t
        for method, args in [
            (pe.solve_fixed_rate, [("N",)]),
            (pe.solve_adaptive_rate, []),
        ]:
            rho, _ = method(inputs, [s], *args)
            print(t, method.__name__, rho)
            assert abs(rho - 0.8 / (3 + t)) < 1e-12
        i = build(pe, d.config("test", t=t, l=l))
        records.append(
            w.evaluate(i, 1, pe.terminal_only_policy(i, 0), (i["probes"][-1],))
        )
    for r in records[1:]:
        for key in (
            "probe_damage",
            "incoming_damage",
            "audit_truth",
            "terminal_increments",
            "outcome",
            "normal_exposure",
            "abrasion_exposure",
            "final_damage",
        ):
            assert r[key] == records[0][key]
        assert r["history"][0]["features"] == records[0]["history"][0]["features"]
    assert records[1]["duration"] == pytest.approx(
        records[0]["duration"] + 1.5, abs=1e-12
    )


def test_moments_noise_damage(study):
    _, d, pe = study
    for a, var in [(0, 0.5), ("M", 1.2), (1, 2)]:
        c = d.config("test", k=a, u=a)
        p = np.array(c["prior"]["joint"])
        assert abs(p.sum() - 1) < 1e-14
        for j, (axis, center, scale) in enumerate(
            [("stiffness", 1000, 250), ("friction", 0.4, 0.1)]
        ):
            x = np.array(c["grid"][axis])
            assert abs(p.sum(1 - j) @ x - center) < 1e-12
            assert abs(p.sum(1 - j) @ ((x - center) / scale) ** 2 - var) < 1e-12
    for s in [0.5, 1, 2]:
        c = d.config("test", s=s)
        for key in ["normal", "traction"]:
            cov = np.array(d.config("test")[key]["covariance"]) * s**2
            g = pe.protocol(c[key], key).noise
            np.testing.assert_allclose(g.factor @ g.factor.T, cov, rtol=1e-14)
            y = np.ones(len(cov)) * 0.0002
            assert (
                abs(
                    g.logpdf(tuple(y), np.zeros_like(y))
                    - multivariate_normal.logpdf(y, cov=cov)
                )
                < 1e-10
            )
    for b, e in [(0.5, 0.5), (1, 1), (2, 2), (2, 0.5), (0.5, 2)]:
        p = ConstitutiveParameters(**d.config("test", b=b, e=e)["mechanics"])
        st = advance_exposure(WorkpieceState(0, 0.08), p, normal=0.1, abrasion=0.002)
        assert abs(st.damage - (1 - 0.92 * math.exp(-b * 0.1 - e * 0.02))) < 1e-14


def test_value_integral(study):
    _, d, pe = study
    for bounds in [(0, 0.2), (0, 0.4), (0.2, 0.6)]:
        for l in [0.25, 0.375, 0.5, 0.75, 1, 1.25, 1.5]:
            c = d.config("test", l=l, d=bounds)
            t = Tiers(**c["tiers"])
            if l in (1, 0.25):
                assert (
                    abs(t.value(0.08) - t.value(0.12) - (0.4 if l == 0.25 else 0))
                    < 1e-14
                )
            prior = Prior(
                pe.Grid(**c["grid"]),
                tuple(map(tuple, c["prior"]["joint"])),
                DamageMarginal(**c["prior"]["damage"]),
                -0.6,
            )
            for j, k in enumerate(c["grid"]["stiffness"]):
                lo, hi = ndtri(j / 5), ndtri((j + 1) / 5)

                def mass(x, lo=lo, hi=hi):
                    return quad(
                        lambda latent: (
                            5
                            * math.exp(-latent * latent / 2)
                            / math.sqrt(2 * math.pi)
                            * ndtr((ndtri(x) + 0.6 * latent) / 0.8)
                        ),
                        lo,
                        hi,
                        epsabs=1e-13,
                    )[0]

                assert abs(prior.conditional(k, sum(bounds) / 2) - mass(0.5)) < 1e-10
                for a in (0, 0.07):
                    q = [
                        mass(
                            np.clip(
                                (1 - (1 - z) * math.exp(a) - bounds[0])
                                / (bounds[1] - bounds[0]),
                                0,
                                1,
                            )
                        )
                        for z in (t.d1, t.d2, t.d3)
                    ]
                    ref = np.diff([0, *q, 1]) @ [1, 0.6, 0.2, 0.05]
                    assert abs(t.expected(prior, k, a) - ref) < 1e-10
