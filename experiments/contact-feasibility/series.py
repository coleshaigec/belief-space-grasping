# pyright: reportAttributeAccessIssue=false

"""Disposable series-compliance fixture, with no research mechanism assumptions."""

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

RADIUS = 0.03
K = 1000
GAMMA = 0.5
TAU = 0.2
MU = 0.4
SLS = KelvinSLS(K, 2 * RADIUS, ConstitutiveParameters(GAMMA, TAU, 0.03, 2.7, 0.1))


def build(dt, mass, iterations=50, dynamic_boundary=False, contact_time=0.003):
    boundary = (
        """
        <body>
          <joint type="slide" axis="0 0 1" damping="0.8"/>
          <inertial pos="0 0 0" mass=".001" diaginertia="1e-6 1e-6 1e-6"/>
        </body>"""
        if dynamic_boundary
        else ""
    )
    return mj.MjModel.from_xml_string(f"""
        <mujoco>
          <option gravity="0 0 0" timestep="{dt}" cone="elliptic" integrator="implicitfast"
                  iterations="{iterations}" tolerance="1e-12"/>
          <worldbody>
            <geom type="plane" size="1 1 .1" friction="{MU} 0 0"/>
            <body pos="0 0 {RADIUS}">
              <freejoint/>
              <geom type="sphere" size="{RADIUS}" mass="{mass}" friction="{MU} 0 0"
                    condim="3" solref="{contact_time} 1" solimp=".99 .99 .001"/>
            </body>
            {boundary}
          </worldbody>
        </mujoco>""")


def step(model, data, state, command, *, tangential=(0.0, 0.0), torque=0.0):
    dt = model.opt.timestep
    dynamic_boundary = model.nv == 7
    boundary = -data.qpos[7] if dynamic_boundary else command
    delta = boundary + data.qpos[2] - RADIUS
    applied = K * max(delta - state.x, 0.0)
    data.qfrc_applied[:6] = [*tangential, -applied, 0.0, torque, 0.0]
    if dynamic_boundary:
        data.qfrc_applied[6] = applied - command
    # The element acts on the face. The plane receives only native contact.
    mj.mj_step(model, data)
    response = SLS.at_compression(state, delta, dt)
    return response.state, delta, applied


def contact(model, data, buffer):
    buffer.fill(0)
    if data.ncon:
        mj.mj_contactForce(model, data, 0, buffer)


def hold(dt, mass, iterations=50, contact_time=0.003):
    model = build(dt, mass, iterations, contact_time=contact_time)
    data = mj.MjData(model)
    state = WorkpieceState()
    buffer = np.zeros(6)
    results = []
    for index in range(round(0.4 / dt) + 1):
        time = index * dt
        state, delta, applied = step(model, data, state, 0.002)
        contact(model, data, buffer)
        expected = 2 * (1 + GAMMA * math.exp(-time * (1 + GAMMA) / TAU)) / (1 + GAMMA)
        results.append((time, delta, applied, buffer[0], expected))
    rows = np.array(results)
    settled = rows[:, 0] >= 0.03
    print(
        f"hold dt={dt:g} mass={mass:g} iterations={iterations} contact_time={contact_time:g}",
        f"final element/reaction/oracle={rows[-1, 2:]}",
        f"RMS element-oracle={np.sqrt(np.mean((rows[settled, 2] - rows[settled, 4]) ** 2)):.6g}",
        f"peak |reaction-element|={np.max(np.abs(rows[:, 3] - rows[:, 2])):.6g}",
        f"settled max |reaction-element|={np.max(np.abs(rows[settled, 3] - rows[settled, 2])):.6g}",
    )


def creep():
    dt = 0.00025
    model = build(dt, 0.001, dynamic_boundary=True)
    data = mj.MjData(model)
    # Start from nominal elastic compression and rest. After that the upper
    # boundary is force-driven only, with an equal and opposite element load.
    force = 2.0
    data.qpos[7] = -force / K
    state = WorkpieceState()
    buffer = np.zeros(6)
    errors = []
    samples = []
    for index in range(round(0.4 / dt) + 1):
        state, delta, applied = step(model, data, state, force)
        contact(model, data, buffer)
        time = index * dt
        expected = force / K * (1 + GAMMA * (1 - math.exp(-time / TAU)))
        samples.append((delta, expected, applied, buffer[0]))
        if time >= 0.03:
            errors.append((delta - expected, applied - force, buffer[0] - applied))
    delta, expected, applied, reaction = samples[-1]
    print(
        "creep final delta/oracle (mm)",
        delta * 1000,
        expected * 1000,
        "element/reaction (N)",
        applied,
        reaction,
        "settled max errors (m,N,N)",
        np.max(np.abs(errors), axis=0),
    )


def release_and_friction():
    dt = 0.00025
    model = build(dt, 0.001)
    data = mj.MjData(model)
    buffer = np.zeros(6)
    state = WorkpieceState()
    for boundary in (0.002, -0.002, 0.002):
        reactions = []
        element_forces = []
        damage_without_reaction = 0.0
        for _ in range(round(0.09 / dt)):
            previous = state
            state, _, applied = step(model, data, state, boundary)
            contact(model, data, buffer)
            reactions.append(buffer[0])
            element_forces.append(applied)
            if buffer[0] == 0:
                damage_without_reaction += state.damage - previous.damage
        print(
            "closure",
            boundary,
            "end element/reaction",
            element_forces[-1],
            buffer[0],
            "no-reaction steps",
            sum(force == 0 for force in reactions),
            "delayed x",
            state.x,
            "damage",
            state.damage,
            "damage at zero reaction",
            damage_without_reaction,
        )

    # Reset each direction. Force and torque act on a free sphere. Contact
    # is native condim=3, which has no direct torsional or rolling resistance.
    for load, torque in (((0.7, 0.0), 0.0), ((0.7, 0.7), 0.0), ((0.7, 0.7), 0.08)):
        mj.mj_resetData(model, data)
        state = WorkpieceState()
        for _ in range(200):
            state, _, applied = step(model, data, state, 0.002)
        ratios = []
        for _ in range(120):
            state, _, applied = step(
                model, data, state, 0.002, tangential=load, torque=torque
            )
            contact(model, data, buffer)
            if buffer[0] > 0:
                ratios.append(np.linalg.norm(buffer[1:3]) / (MU * buffer[0]))
        assert ratios and max(ratios) < 1 + 1e-9
        print(
            "friction load/torque",
            load,
            torque,
            "peak cone fraction",
            max(ratios),
            "end contact (normal,tangents)",
            buffer[:3],
            "linear/angular speed",
            np.linalg.norm(data.qvel[:2]),
            np.linalg.norm(data.qvel[3:]),
        )


def throughput():
    model = build(0.00025, 0.001)
    data = mj.MjData(model)
    for series in (False, True):
        elapsed = []
        for _ in range(5):
            mj.mj_resetData(model, data)
            state = WorkpieceState()
            data.qfrc_applied[2] = -2.0
            start = perf_counter()
            for _ in range(5000):
                if series:
                    state, _, _ = step(model, data, state, 0.002)
                else:
                    mj.mj_step(model, data)
            elapsed.append(perf_counter() - start)
        print(
            "step/s",
            "series" if series else "fixed load native",
            5000 / median(elapsed),
        )


if __name__ == "__main__":
    print("MuJoCo", mj.__version__)
    for timestep in (0.001, 0.0005, 0.00025):
        hold(timestep, 0.001)
    for face_mass in (0.01, 0.05):
        hold(0.00025, face_mass)
    for timestep in (0.00025, 0.000125, 0.0000625):
        hold(timestep, 0.001, contact_time=0.0005)
    for iterations in (1, 5):
        hold(0.00025, 0.001, iterations)
    creep()
    release_and_friction()
    throughput()
