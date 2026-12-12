"""Compile the bounded cradle family and check the configured swept-volume bound."""

import json
from pathlib import Path

import numpy as np
import pytest


def test_clearance(monkeypatch):
    monkeypatch.syspath_prepend(str(Path.cwd()))
    monkeypatch.syspath_prepend(str(Path("experiments/volumetric").resolve()))
    from experiments.volumetric.cradle16 import CFG, clearance
    from experiments.volumetric.hardening import build

    platform = json.loads(Path("configs/cartesian-synthetic.json").read_text())[
        "platform"
    ]
    h = CFG["height"]
    low = platform["z_axis"]["limits"][0]
    assert low - platform["jaw_half"][2] - h == pytest.approx(-0.0012)
    with pytest.raises(ValueError):
        clearance(low, 0.05)
    with pytest.raises(ValueError):
        clearance(0.05, low)
    assert clearance(0.05, 0.05) == pytest.approx(0.0088)
    for scale in CFG["scales"]:
        m, d, ids, w, _ = build(
            None,
            "fixture",
            height=0.02 * scale + 0.0005 + CFG["initial_lift"],
            external_bonds=True,
            weighted=True,
            cradle=CFG,
            scale=scale,
            jaw=0.6,
            support=0.4,
            dt=CFG["dt"],
        )
        for j in (0, 1):
            for side in (-1, 1):
                geom = m.geom(f"cradle_{j}_{side}")
                assert geom.bodyid[0] == 0 and geom.friction[0] == 0.4
                assert geom.pos[2] + geom.size[2] == pytest.approx(h)
                assert abs(geom.pos[j]) - geom.size[j] == pytest.approx(CFG["inner"][j])
        assert m.geom("minus_y").friction[0] == 0.6 and m.nflexstiffness == 0
        assert not d.ncon
        np.testing.assert_allclose(
            np.ptp(d.xpos[ids], axis=0),
            np.array([0.06, 0.05, 0.04]) * scale,
            rtol=1e-13,
        )
        assert np.isclose(w.sum(), 1)
        print("C1", scale, d.ncon, "initial contacts, z margin", d.qpos[1] - 0.035 - h)
