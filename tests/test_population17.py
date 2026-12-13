"""Geometry integration and independent unloaded/loaded timing regressions."""

import json
import math
from dataclasses import asdict, replace
from pathlib import Path
from runpy import run_path

import numpy as np
import pytest

from adaptive_grasping.information import Information
from adaptive_grasping.mechanics import KelvinSLS, WorkpieceState
from adaptive_grasping.reduced import Station
from adaptive_grasping.scenarios import BankSpec, Population, generate_bank, identity
from adaptive_grasping.transport import Transport

cfg = json.loads(Path("configs/population17-synthetic.json").read_text())
pop = Population.parse(cfg.pop("population"))
bank = BankSpec(pop, **cfg)
fixture = run_path("experiments/policy16.py")


def test_population():
    samples = [bank.sample(i) for i in range(bank.count)]
    assert len({s.scenario_id for s in samples}) == len(samples)
    assert len({s.position for s in samples}) == len(samples)
    assert len({s.orientation_wxyz for s in samples}) == len(samples)
    for i, s in enumerate(samples):
        assert bank.sample(i) == s
        g = s.geometry
        assert 0.0294 <= g.a <= 0.0306
        assert g.mass == pytest.approx(
            1000 * 4 * math.pi * g.a * g.b * g.c / 3, abs=1e-15
        )
        assert (
            abs(s.position[1]) + math.hypot(g.a * math.sin(0.02), g.b) + 0.0005 < 0.027
        )


def test_bank_integration(tmp_path):
    small = replace(bank, count=2)
    stored = generate_bank(small, tmp_path / "mini.json")
    p = fixture["base"]["PRIOR"]
    grid = replace(p.grid, force=(1.0, 1.5))
    data = fixture["artifact"](grid, small.sample(0).geometry)
    ids = [s.scenario_id for s in stored]
    data.update(
        schema="population-joint-v1",
        bank_id=stored.bank_id,
        trial_ids=ids,
        seed=bank.seed,
    )
    del data["domain"]["geometry"]
    data["domain"]["population"] = asdict(pop)
    for row in data["records"]:
        row["id"] = ids[int(row["id"])]

    def load():
        return Transport(
            json.loads(json.dumps(data)),
            grid,
            pop,
            source="synthetic",
            expected_digest=identity(data),
        )

    tr = load()
    evalbank = replace(small, namespace="evaluation")

    def station(b, i):
        return Station(
            replace(p, grid=grid),
            b,
            i,
            fixture["model"],
            fixture["W"],
            0.1,
            0.5,
            2,
            transport=tr,
        )

    gs = [station(evalbank, i).observe().geometry for i in range(2)]
    assert gs[0] != gs[1]
    assert len(tr.actions) == 2 and len(tr.actions[0].records) == 4
    assert (
        len(
            {
                tr.sample(
                    500, 0.3, tr.actions[0].action, 0, g, np.random.default_rng(5)
                )
                for g in gs
            }
        )
        == 1
    )
    with pytest.raises(ValueError):
        station(fixture["bank"], 0)
    data["trial_ids"].reverse()
    with pytest.raises(ValueError):
        load()


def test_unloaded_time():
    f = fixture["base"]
    s = Information.initial(fixture["station"](f["PRIOR"], 0).observe(), 2)
    model = replace(
        f["MODEL"],
        normal=replace(f["MODEL"].normal, approach=0.45, hold=0.2, recovery=0.48),
    )
    a = f["N"]
    assert model.normal.seconds == pytest.approx(1.13)
    with pytest.raises(ValueError):
        replace(model.normal, approach=-1)
    initial = WorkpieceState(x=0.001)
    state, mean = model.actual(initial, 500, 0.3, 0.05, a)
    x0 = 0.001 * math.exp(-0.45 / 0.2)
    xh = x0 * math.exp(-1) + a.force / 500 * (1 - math.exp(-1))
    assert state.x == pytest.approx(xh * math.exp(-0.48 / 0.2), abs=1e-15)
    assert mean[0] == pytest.approx(xh + a.force / 500, abs=1e-15)
    active = KelvinSLS(500, 0.05, model.params).at_force(
        WorkpieceState(x=x0), a.force, 0.2
    )
    assert state.normal_exposure == pytest.approx(
        active.state.normal_exposure, abs=1e-14
    )
    pred = replace(s.prediction, x=np.full((2, 2), 0.001))
    features, nxt = model.predict_from(s.observed, pred, a)
    assert features[0, 0, 0] == pytest.approx(mean[0], abs=1e-15)
    assert nxt.x[0, 0] == pytest.approx(state.x, abs=1e-15)
    assert nxt.normal[0, 0] == pytest.approx(state.normal_exposure, abs=1e-14)
