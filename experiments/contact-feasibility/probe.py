# pyright: reportAttributeAccessIssue=false

"""Disposable single-interface feasibility fixture. All parameters are synthetic."""

import math
from statistics import median
from time import perf_counter

import mujoco as mj
import numpy as np

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)

DT = 0.001
MU = 0.4
sls = KelvinSLS(1000, 0.06, ConstitutiveParameters(0.5, 0.2, 0.03, 2.7, 0.1))


def model(native):
    mask = 1 if native else 0
    return mj.MjModel.from_xml_string(f"""
    <mujoco><option gravity="0 0 0" timestep="{DT}" cone="elliptic"
        solver="Newton" iterations="50" tolerance="1e-12"/>
      <worldbody>
        <geom type="plane" size="1 1 .1" friction=".4 0 0"/>
        <body pos="0 0 .03">
          <joint type="slide" axis="0 0 1"/>
          <joint type="slide" axis="1 0 0"/>
          <geom type="sphere" size=".03" mass=".1" friction=".4 0 0"
            contype="{mask}" conaffinity="{mask}"/>
        </body>
      </worldbody>
    </mujoco>""")


def solve(mode, m, d, delta, fn, load):
    # Hold the fixture pose and use sliding velocity to measure the saturated cap.
    d.qpos[:] = [-delta, 0]
    d.qvel[:] = [0, 0.25]
    d.qacc_warmstart[:] = 0
    d.qfrc_applied[:] = [
        fn if mode == "proxy" else -fn if mode == "external" else 0,
        load,
    ]
    if mode == "proxy":
        m.dof_frictionloss[1] = MU * fn
    mj.mj_forward(m, d)
    if mode == "proxy":
        return d.qfrc_applied[0], abs(d.qfrc_constraint[1]), d.ncon
    f = np.zeros(6)
    if d.ncon:
        mj.mj_contactForce(m, d, 0, f)
    return f[0], np.linalg.norm(f[1:3]), d.ncon


print("MuJoCo", mj.__version__)
for delta in (0.001, 0.002, 0.003):
    state = WorkpieceState()
    for hold in (0.0, 0.4):
        response = sls.at_compression(state, delta, hold)
        expected = 1000 * delta * (2 / 3 + math.exp(-hold * 1.5 / 0.2) / 3)
        assert math.isclose(response.force, expected, rel_tol=1e-12)
        for mode in ("native", "external", "proxy"):
            m = model(mode != "proxy")
            result = solve(mode, m, mj.MjData(m), delta, response.force, 3.0)
            if mode == "proxy":
                assert np.allclose(result[:2], (expected, MU * expected), atol=1e-10)
            print(
                mode,
                "delta",
                delta,
                "hold",
                hold,
                "SLS",
                round(expected, 6),
                "normal",
                round(result[0], 6),
                "tangent",
                round(result[1], 6),
                "ncon",
                result[2],
            )

# Allow the normal DOF to move. Does a native contact equilibrate to the
# imposed traction, and does lateral loading preserve that equality?
m = model(True)
for fn, load in ((2.0, 0.3), (2.0, 1.2), (3.0, 0.3)):
    d = mj.MjData(m)
    d.qfrc_applied[:] = [-fn, load]
    for _ in range(1000):
        mj.mj_step(m, d)
    f = np.zeros(6)
    mj.mj_contactForce(m, d, 0, f)
    print(
        "settled native",
        fn,
        load,
        "penetration",
        -d.qpos[0],
        "force",
        f[:3],
        "velocity",
        d.qvel[:],
    )


# Clean data reset and persistent model-field restoration. No callbacks.
def rollout(m, d, delta, steps, proxy):
    mj.mj_resetData(m, d)
    m.dof_frictionloss[1] = 0.0
    d.qpos[0] = -delta
    state = WorkpieceState()
    for _ in range(steps):
        if proxy:
            # Prescribed compression input is held independently of body motion
            # for this throughput fixture. Balance normal force on the slider.
            response = sls.at_compression(state, delta, DT)
            state = response.state
            d.qfrc_applied[:] = [0.0, 1.0]
            m.dof_frictionloss[1] = MU * response.force
        mj.mj_step(m, d)
    return np.r_[d.qpos, d.qvel, state.x, state.damage]


for proxy in (False, True):
    m = model(not proxy)
    d = mj.MjData(m)
    a = rollout(m, d, 0.002, 100, proxy)
    rollout(m, d, 0.003, 100, proxy)
    b = rollout(m, d, 0.002, 100, proxy)
    fresh = model(not proxy)
    c = rollout(fresh, mj.MjData(fresh), 0.002, 100, proxy)
    assert np.array_equal(a, b) and np.array_equal(a, c)
    timings = []
    for _ in range(5):
        start = perf_counter()
        rollout(m, d, 0.002, 10000, proxy)
        timings.append(perf_counter() - start)
    print(
        "reuse+throughput",
        "proxy" if proxy else "native",
        "A/B/A/fresh bitwise",
        "steps/s",
        round(10000 / median(timings)),
    )

m = model(False)
r = solve("proxy", m, mj.MjData(m), 0.0, 0.0, 3.0)
assert r == (0.0, 0.0, 0)
print("proxy zero normal => zero retention")
