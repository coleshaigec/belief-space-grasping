# pyright: reportAttributeAccessIssue=false
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from adaptive_grasping.scenarios import BankSpec, Population
from adaptive_grasping.simulation.cartesian import Cartesian, Platform
from adaptive_grasping.trajectory import Parabola, Quintic

CONFIG = json.loads(Path("configs/cartesian-synthetic.json").read_text())
C = Platform.parse(CONFIG["platform"])
A = BankSpec(Population.parse(CONFIG["population"]), "evaluation", 505, 1, True).sample(
    0
)
PATH = Parabola(**CONFIG["path"])
LAW = Quintic(CONFIG["duration"])


def test_t1_mass_and_principal_inertia():
    m = Cartesian(C, A).model
    a, b, c = 0.03, 0.025, 0.02
    mass = 1000 * 4 * math.pi * a * b * c / 3
    expected = np.array(
        [
            mass,
            mass * (b * b + c * c) / 5,
            mass * (a * a + c * c) / 5,
            mass * (a * a + b * b) / 5,
        ]
    )
    body = m.body("workpiece")
    np.testing.assert_allclose(m.geom("fruit").size, [a, b, c], rtol=1e-13)
    for actual in [
        [A.geometry.mass, *A.geometry.inertia],
        [body.mass[0], *body.inertia],
    ]:
        print("T1 expected", expected.tolist(), "actual", actual)
        np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=0)


def test_t2_motion():
    r = Cartesian(replace(C, gravity=0), replace(A, position=(0, 0.14, 0.08)))
    for target in [
        (0.08, 0.11, 0.08),
        (0.22, 0.07, 0.08),
        (0.22, 0.07, 0.12),
        (0.08, 0.11, 0.06),
    ]:
        r.command(*target)
        for _ in range(500):
            r.step()
            assert r.data.ncon == 0
        o = r.observe()
        actual = np.array([*o["q"][:2], o["opening"]])
        print("T2", target, actual.tolist(), "errors", (actual - target).tolist())
        np.testing.assert_allclose(actual, target, atol=1e-6, rtol=0)
        assert (
            abs(
                sum(r.data.geom(name).xpos[1] for name in ("plus_y", "minus_y"))
                - 2 * C.center_y
            )
            < 1e-12
        )
    with pytest.raises(ValueError):
        r.command(0.1, 0.11, 0.14)


def test_t3_spatial():
    for u, x, z in [
        (0, 0, 0.05),
        (0.25, 0.075, 0.125),
        (0.5, 0.15, 0.15),
        (0.75, 0.225, 0.125),
        (1, 0.30, 0.05),
    ]:
        sample = PATH.spatial(u)
        print("T3", u, sample)
        np.testing.assert_allclose(
            sample, [(x, z), (0.3, 0.4 * (1 - 2 * u)), (0, -0.8)], atol=1e-14, rtol=0
        )
    with pytest.raises(ValueError):
        PATH.spatial(1.01)


def test_t4_time():
    for t in (0, 1):
        assert PATH.timed(t, LAW)[1:] == ((0, 0), (0, 0))
    print("T4 midpoint", LAW(0.5), PATH.timed(0.5, LAW))
    assert LAW(0.5)[0] == 0.5
    np.testing.assert_allclose(
        PATH.timed(0.5, LAW),
        [(0.15, 0.15), (0.5625, 0), (0, -2.8125)],
        atol=1e-14,
        rtol=0,
    )
    for T in (1, 1.7):
        law = Quintic(T)
        h = 0.0001 * T
        for fraction in (0.1, 0.3, 0.5, 0.7, 0.9):
            t = T * fraction
            left, mid, right = [
                np.array(PATH.timed(t + i * h, law).position) for i in (-1, 0, 1)
            ]
            numerical = np.array(
                [(right - left) / (2 * h), (left - 2 * mid + right) / h**2]
            )
            exact = PATH.timed(t, law)[1:]
            print("T4", T, t, "FD errors", (numerical - exact).tolist())
            np.testing.assert_allclose(numerical, exact, atol=5e-7, rtol=0)
    assert PATH.timed(0.5, lambda t: (t, 1, 0)) == PATH.spatial(0.5)


def history(r: Cartesian):
    rows = []
    for i in range(1001):
        sample = PATH.timed(i / 1000, LAW)
        r.command(*sample.position, 0.1)
        obs = r.observe()
        assert all(set(c["geoms"]) == {"fruit", "table"} for c in obs["contacts"])
        assert abs(obs["time"] - i / 1000) < 1e-12
        assert np.all(
            (r.data.qpos[:4] >= r.model.jnt_range[:4, 0])
            & (r.data.qpos[:4] <= r.model.jnt_range[:4, 1])
        )
        rows.append(np.r_[r.data.qpos, r.data.qvel, r.data.qacc])
        if i < 1000:
            r.step()
    return np.array(rows)


def test_t5_t6_tracking_and_isolation():
    r = Cartesian(C, A)
    first = history(r)
    assert np.isfinite(first).all()
    actual = first[:, [0, 1, 11, 12, 21, 22]]
    reference = np.array([PATH.timed(i / 1000, LAW) for i in range(1001)]).reshape(
        -1, 6
    )
    peak = np.max(abs(actual - reference), axis=0)
    print("T5 peak x,z,vx,vz,ax,az", peak.tolist())
    assert np.all(peak < [0.008, 0.008, 0.035, 0.035, 1.3, 1.3])
    b = BankSpec(
        Population.parse(
            {
                **CONFIG["population"],
                "radius": 0.024,
                "position": [0.05, 0, 0.02],
                "rotation_xyz": [0, 0, 0.2],
            }
        ),
        "evaluation",
        506,
        1,
        True,
    ).sample(0)
    other = Cartesian(C, b)
    assert other.model.body("workpiece").mass[0] != r.model.body("workpiece").mass[0]
    history(other)
    for scene in (other, r):
        scene.command(0.2, 0.08, 0.09)
        scene.data.qfrc_applied[:] = 1
        scene.data.xfrc_applied[:] = 2
    r.reset()
    assert not r.data.qfrc_applied.any() and not r.data.xfrc_applied.any()
    np.testing.assert_array_equal(r.data.ctrl, C.targets(*C.initial))
    fresh = Cartesian(C, A)
    for key in ("body_mass", "body_inertia", "geom_size"):
        np.testing.assert_array_equal(getattr(r.model, key), getattr(fresh.model, key))
    for candidate in (r, fresh):
        replay = history(candidate)
        print("T6 max absolute difference", np.max(abs(first - replay)))
        np.testing.assert_array_equal(first, replay)


def test_t7_frames_and_reaction():
    r = Cartesian(C, A)
    o = r.observe()
    np.testing.assert_allclose(o["relative"], [0, 0, -0.03], atol=1e-14)
    assert o["opening"] == pytest.approx(0.1) and o["time"] == 0 and o["dt"] == 0.001
    assert o["quaternion"] == [1, 0, 0, 0]
    r.data.qvel[4:7] = [0.1, -0.2, 0.3]
    r.data.qvel[:2] = [0.04, 0.01]
    np.testing.assert_allclose(
        r.observe()["relative_velocity"], [0.06, -0.2, 0.29], atol=1e-14
    )
    r.reset()
    for _ in range(500):
        r.step()
    o = r.observe()
    print("T7", o)
    assert o["contacts"]
    upward = 0
    for contact in o["contacts"]:
        assert set(contact["geoms"]) == {"fruit", "table"} and contact["normal"] >= 0
        upward += contact["force_world"][2] * (
            1 if contact["geoms"][1] == "fruit" else -1
        )
    assert upward == pytest.approx(A.geometry.mass * C.gravity, abs=0.002)


def test_offset_frame_and_compiled_reference_pose():
    cfg = replace(C, initial=(0.12, 0.1, 0.09), center_y=0.03)
    robot = Cartesian(
        cfg,
        replace(A, position=(0.13, 0.02, 0.02), orientation_wxyz=(0.5, 0.5, 0.5, 0.5)),
    )
    o = robot.observe()
    np.testing.assert_allclose(
        robot.data.body("gripper").xpos, [0.12, 0.03, 0.1], rtol=0, atol=1e-14
    )
    np.testing.assert_allclose(o["relative"], [0.01, -0.01, -0.08], rtol=0, atol=1e-14)
    assert o["quaternion"] == [0.5] * 4
    assert o["opening"] == pytest.approx(0.09)
    assert robot.model.nu == 4
    np.testing.assert_array_equal(
        robot.model.jnt_range[:4],
        [axis.limits for axis in (C.x_axis, C.z_axis, C.jaw_axis, C.jaw_axis)],
    )
