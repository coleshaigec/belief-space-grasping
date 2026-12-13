"""Analytic fee propagation and artist-level figure checks."""

import hashlib
import importlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from matplotlib.collections import LineCollection

from adaptive_grasping.economics import Outcome, Terminal, expected_terminal, realize
from adaptive_grasping.incoming import Tiers
from adaptive_grasping.mechanics import ConstitutiveParameters, WorkpieceState
from analysis import generate_manuscript_figures as cli
from analysis import manuscript_data as md
from analysis import manuscript_plots as mp


@pytest.mark.parametrize("fee", [0, 0.25, 0.5])
def test_drop(fee):
    t = Terminal(Outcome.DROP, 0.12, 0.03, 6)
    tiers = Tiers(1, 0.2, 0.4, 0.6, 0.6, 0.2, 0.05)
    c = realize(
        t,
        WorkpieceState(),
        ConstitutiveParameters(1, 0.2, 1, 2.7, 0.1),
        tiers,
        0.5,
        4,
        (),
        drop_cost=fee,
    )
    assert c.final and c.final.damage == 1 and c.gross == 0.05 and c.duration == 10
    assert c.reward == 0.05 - fee
    key = (500, 0.2)
    v, h = expected_terminal(
        {key: 1},
        {key: [t, Terminal(Outcome.FAILED, 0, 0, 4.5)]},
        {key: 0},
        tiers,
        beta=1,
        eta=10,
        cost=0.5,
        prior=None,
        known_initial=0.1,
        drop_cost=fee,
    )
    assert abs(v - (0.55 - fee) / 2) < 1e-14 and h == 5.25
    with pytest.raises(ValueError):
        replace(c, drop_cost=-1)


@pytest.mark.archived_transport
def test_rate_fee(monkeypatch):
    monkeypatch.syspath_prepend("experiments")
    pe = importlib.import_module("production_experiment")
    cfg = json.loads(Path("configs/wb111/A3.json").read_text())
    cfg["intervals"] = 12
    cfg["evaluation"]["count"] = 2
    cfg["calibration"]["count"] = 1
    inputs = pe.build_inputs(cfg, Path(cfg["transport_artifact"]))
    state = pe.initial_states(inputs)[0]
    old = inputs["terminal_model"]
    cfg["drop_cost"] = 0.5
    changed = pe.build_inputs(cfg, Path(cfg["transport_artifact"]))
    fee = changed["terminal_model"]

    def expected(pred):
        x = old(pred)
        return replace(
            x,
            reward=x.reward
            - 0.5
            * np.array(
                [
                    [
                        sum(r.outcome == Outcome.DROP for r in cell) / len(cell)
                        for cell in action
                    ]
                    for action in old.rows
                ]
            ),
        )

    np.testing.assert_allclose(
        fee(state.prediction).reward,
        expected(state.prediction).reward,
        rtol=0,
        atol=1e-14,
    )
    ref = dict(inputs, terminal_model=expected)
    for fn, args in [
        (pe.solve_fixed_rate, [inputs["probes"][:2]]),
        (pe.solve_adaptive_rate, []),
    ]:
        rho, psi = fn(changed, [state], *args)
        value, _ = fn(ref, [state], *args)
        print("fee check", fn.__name__, value, rho)
        assert abs(rho - value) < 1e-12 and abs(psi(rho)) < 1e-10


def test_accounting():
    def row(i, v, t, z):
        return {
            "scenario_id": i,
            "gross": v,
            "reward": v - (0 if z == "SUCCESS" else 0.5),
            "duration": t,
            "incoming_value": 1,
            "probe_value": 0.9,
            "probe_count": 0,
            "history": [{}],
            "outcome": z,
        }

    a = [row(1, 0.8, 2, "SUCCESS"), row(2, 0.6, 4, "FAILED")]
    q = md.aggregate_policy_metrics(a, 0.5)
    np.testing.assert_allclose(
        [
            q[k]
            for k in [
                "rate",
                "gross_rate",
                "failed_rate",
                "deliveries",
                "throughput",
                "probe_loss",
                "terminal_loss",
            ]
        ],
        [0.9 / 6, 1.4 / 6, 0.5 / 6, 1 / 6, 2 / 6, 0.1, 0.2],
        atol=1e-14,
        rtol=0,
    )
    with pytest.raises(ValueError):
        md.calculate_paired_reward_rate_difference(a, a[::-1], np.eye(2))
    b = [row(1, 0.2, 2, "SUCCESS"), row(2, 0.8, 4, "SUCCESS")]
    p = md.calculate_paired_reward_rate_difference(a, b, np.eye(2))
    np.testing.assert_allclose(
        [p["delta"], p["lo"], p["hi"]],
        [-0.1 / 6, -0.163125, 0.288125],
        rtol=0,
        atol=1e-14,
    )


def test_artists():
    frame = pd.DataFrame(
        {
            "population": ["Pristine", "Mixed", "Mixed", "Pristine"],
            "tolerance": [1, 0.5, 1, 0.5],
            "probe_count": [1, 1, 2, 0],
        }
    )
    fig, ax = mp.plot_commercial_tolerance_probe_count(frame)
    assert ax.lines[0].get_label() == "Pristine"
    np.testing.assert_array_equal(ax.lines[0].get_xdata(), [0.5, 1])
    np.testing.assert_array_equal(ax.lines[0].get_ydata(), [0, 1])
    mp.plt.close(fig)
    with pytest.raises(ValueError):
        mp.plot_commercial_tolerance_probe_count(frame.iloc[:3])
    d = frame.assign(policy="P4", against="P3", delta=0.1, lo=-0.2, hi=0.15)
    fig, ax = mp.plot_policy_advantage_sweep(d, against="P3")
    segments = ax.collections[0]
    assert isinstance(segments, LineCollection)
    np.testing.assert_allclose(segments.get_segments()[0], [[0.5, -0.2], [0.5, 0.15]])
    mp.plt.close(fig)
    with pytest.raises(ValueError):
        mp.plot_policy_advantage_sweep(d)
    with pytest.raises(ValueError):
        mp.plot_policy_advantage_sweep(d.assign(lo=0.3), against="P3")


def test_grid_flow():
    d = pd.DataFrame(
        {"x": [1, 0, 0, 1], "y": [3, 2, 3, 2], "probe_count": [4, 1, 3, 2]}
    )
    np.testing.assert_array_equal(md.prepare_regime_grid(d), [[1, 2], [3, 4]])
    with pytest.raises(ValueError):
        md.prepare_regime_grid(d.iloc[1:])
    fig, ax = mp.plot_probing_regime_map(d)
    np.testing.assert_equal(
        np.asarray(ax.collections[0].get_offsets()).tolist(),
        [[0, 2], [1, 2], [0, 3], [1, 3]],
    )
    mp.plt.close(fig)
    f = pd.DataFrame(
        {
            "scenario_id": range(4),
            "first": "TRACTION",
            "force": 0.2,
            "second": ["NORMAL", "STOP", "TRACTION", "STOP"],
            "delta": 0.012,
        }
    )
    fig, ax = mp.plot_adaptive_continuation_tree(f)
    txt = " ".join(a.get_text() for a in ax.texts)
    assert "2 (50.0%)" in txt and "Normal   1" in txt and "+0.012000" in txt
    mp.plt.close(fig)


def test_generate(tmp_path):
    folder = tmp_path / "sources"
    folder.mkdir()
    p = folder / "tolerance.csv"
    p.write_text("tolerance,population,probe_count\n0.5,Mixed,1\n1,Mixed,0\n")
    meta = {"rows": 2, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    (folder / "sources.json").write_text(json.dumps({"tolerance": meta}))
    out = tmp_path / "test"
    id_ = "commercial-tolerance"
    result = cli.generate(tmp_path, out, [id_])
    assert result[id_]["sha256"] == meta["sha256"]
    assert all(
        (out / "principal" / f"{id_}.{ext}").stat().st_size
        for ext in ["csv", "png", "pdf"]
    )
    p.write_text("bad")
    with pytest.raises(ValueError):
        md.load_source(tmp_path, "tolerance")
