# pyright: reportAttributeAccessIssue=false
"""P8 bounded experiment. Replace native elasticity by a central-force edge network."""

import sys
from pathlib import Path
from time import perf_counter
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from hardening import reactions
from solid import reset, xml

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)


def model_text(force):
    root = ET.fromstring(xml(dt=0.00025, z=0.05))
    option = root.find("option")
    assert option is not None
    option.set("gravity", "0 0 0")
    flex = root.find(".//flexcomp")
    assert flex is not None
    elasticity = flex.find("elasticity")
    assert elasticity is not None
    flex.remove(elasticity)
    # No native continuum response in this comparison. Constant downward gravity is disabled.
    for joint in root.findall(".//joint"):
        if joint.get("name") in ("minus_y", "plus_y"):
            joint.set("ref", ".0255")
            joint.set("damping", "3")
    for body in root.findall(".//body"):
        if body.get("name") in ("minus_y", "plus_y"):
            body.set(
                "pos",
                "0 " + str(0.0315 if body.get("name") == "plus_y" else -0.0315) + " 0",
            )
    if force:
        actuators = root.find("actuator")
        assert actuators is not None
        for drive in list(actuators)[2:]:
            actuators.remove(drive)
    return ET.tostring(root, encoding="unicode")


def audit():
    m = mj.MjModel.from_xml_string(xml())
    print(
        "MuJoCo",
        mj.__version__,
        "plugins",
        [p.name for p in Path(mj.PLUGINS_DIR).iterdir()],
    )
    print(
        "API",
        [
            name
            for name in dir(mj)
            if "flex" in name or "passive" in name or "rest" in name
        ],
    )
    print(
        "Candidate arrays",
        [
            (x, getattr(m, x).shape)
            for x in ("flexedge_length0", "flex_vert0", "flex_stiffness", "qpos_spring")
        ],
    )
    print("internal state", m.na, m.npluginstate)
    schema = mj.mj_printSchema(False, False)
    print(schema[schema.index("flexcomp") :][:1600])
    print("Scalar comparison")
    oracle = KelvinSLS(1000, 0.05, ConstitutiveParameters(1, 0.2, 0, 2, 0.1))
    for t in (0, 0.1, 0.2):
        print(
            t,
            oracle.at_compression(WorkpieceState(), 0.002, t).force,
            oracle.at_force(WorkpieceState(), 2, t).nominal_compression,
        )
    print("recovery", oracle.recover(WorkpieceState(0.002), 0.2))


def test(out, force):
    name = "force" if force else "hold"
    text = model_text(force)
    (out / f"{name}.xml").write_text(text)
    m = mj.MjModel.from_xml_string(text)
    d = mj.MjData(m)
    if force:
        mj.mj_resetData(m, d)
        d.ctrl[:] = d.qpos[:2]
        mj.mj_forward(m, d)
    else:
        reset(m, d)
    assert m.nflexstiffness == 0 and m.flex_edgestiffness[0] == 0
    assert np.array_equal(m.body_dofadr[m.flex_vertbodyid], np.arange(4, m.nv, 3))
    dt = m.opt.timestep
    a, b = m.flex_edge.T
    rest = d.flexvert_xpos.copy()
    L = m.flexedge_length0.copy()
    # Reference scale from the linear compliance between opposed Y poles.
    e = (rest[b] - rest[a]) / L[:, None]
    matrix = np.zeros((len(a), len(rest), 3))
    matrix[np.arange(len(a)), a] = -e
    matrix[np.arange(len(a)), b] = e
    B = matrix.reshape(len(a), -1)
    load = np.zeros_like(rest)
    load[rest[:, 1].argmin(), 1] = 1.0
    load[rest[:, 1].argmax(), 1] = -1.0
    k = 1000 * load.ravel() @ np.linalg.pinv(B.T @ B) @ load.ravel()
    memory = np.zeros(len(a))
    rows = []
    elapsed = perf_counter()
    for i in range(round(1.4 / dt)):
        t = i * dt
        # Smooth 50 ms ramps into a .65 s hold. Open jaws for free recovery.
        y = np.clip(t / 0.05, 0, 1)
        ramp = y * y * (3 - 2 * y)
        if not force:
            if t < 0.7:
                d.qpos[2:4] = 0.0255 - 0.001 * ramp
                d.qvel[2:4] = -0.001 * 6 * y * (1 - y) / 0.05
            else:
                d.qpos[2:4] = min(0.031, 0.0245 + 0.065 * (t - 0.7))
                d.qvel[2:4] = 0.065 if t < 0.8 else 0
            d.ctrl[2:] = d.qpos[2:4]
        else:
            d.qfrc_applied[2:4] = -2 * ramp if t < 0.7 else (1.0 if t < 0.74 else 0.0)
        pos = rest + d.qpos[4:].reshape(-1, 3)
        velocity = d.qvel.copy()
        vel = velocity[4:].reshape(-1, 3)
        edge = pos[b] - pos[a]
        lengths = np.linalg.norm(edge, axis=1)
        axis = edge / lengths[:, None]
        stretch = lengths - L
        rate = np.sum((vel[b] - vel[a]) * axis, axis=1)
        magnitude = k * (stretch - memory) + 0.25 * rate
        nodal = np.zeros_like(rest)
        np.add.at(nodal, a, magnitude[:, None] * axis)
        np.add.at(nodal, b, -magnitude[:, None] * axis)
        d.qfrc_applied[4:] = nodal.ravel()
        energy = (
            0.5 * k * ((stretch - memory) ** 2 + memory**2).sum()
            + 0.5 * m.body_mass[7] * (vel**2).sum()
        )
        gap = d.qpos[2:4].sum()
        mj.mj_step(m, d)
        if d.warning.number.any():
            raise RuntimeError("solver warning")
        np.testing.assert_allclose(pos, d.flexvert_xpos, atol=1e-12, rtol=0)
        f, _, _, _, _ = reactions(m, d, velocity, False)
        volume = np.linalg.det(
            pos[m.flex_elem.reshape(-1, 4)][:, 1:]
            - pos[m.flex_elem.reshape(-1, 4)][:, :1]
        )
        rows.append(
            [
                t,
                gap,
                f[1, 1],
                -f[2, 1],
                np.ptp(pos[:, 1]),
                energy,
                np.linalg.norm(nodal.sum(0)),
                np.linalg.norm(np.cross(pos, nodal).sum(0)),
                np.linalg.norm(memory),
                volume.max(),
                *pos.mean(0),
            ]
        )
        memory += (0.5 * stretch - memory) * (-np.expm1(-10 * dt))
    a = np.array(rows)
    print(
        name,
        "k_edge",
        k,
        "loop seconds",
        perf_counter() - elapsed,
        "max net internal N,Nm",
        abs(a[:, 6:8]).max(0),
        "max determinant",
        a[:, 9].max(),
        "peak E",
        a[:, 5].max(),
        "free positive increments",
        np.maximum(0, np.diff(a[3600:, 5])).sum(),
    )
    for time in (0.05, 0.15, 0.25, 0.69, 0.9, 1.1, 1.399):
        r = a[round(time / dt)]
        print(
            name,
            time,
            "mean N",
            r[2:4].mean(),
            "closure",
            0.051 - r[1],
            "span",
            r[4],
            "E",
            r[5],
            "memory",
            r[8],
        )
    np.savetxt(
        out / f"{name}.csv",
        a,
        delimiter=",",
        header="t,gap,left,right,width,energy,sum_force,sum_torque,memory_norm,max_signed_det,cx,cy,cz",
    )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    audit()
    for force in (False, True):
        test(out, force)
