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

from adaptive_grasping.bonds import Network
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)


def model_text(force, n=3, timestep=0.00025):
    root = ET.fromstring(xml(n=n, dt=timestep, z=0.05))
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


def test(
    out,
    force,
    target=1000.0,
    gamma=1.0,
    tau=0.2,
    damping=0.25,
    repeat=False,
    n=3,
    timestep=0.00025,
):
    name = "force" if force else "hold"
    name += f"-{target:g}-{n}" + ("-repeat" if repeat else "")
    text = model_text(force, n, timestep)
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
    rest = d.flexvert_xpos.copy()
    net = Network(rest, m.flex_edge, target, gamma, tau, damping)
    k = net.law.k
    mass = m.body_mass[m.flex_vertbodyid]
    rows = []
    elapsed = perf_counter()
    for i in range(round((2.3 if repeat else 1.4) / dt)):
        t = i * dt
        if repeat and t >= 0.9:
            t -= 0.9
        # Smooth 50 ms ramps into a .65 s hold. Open jaws for free recovery.
        y = np.clip(t / 0.05, 0, 1)
        ramp = y * y * (3 - 2 * y)
        if not force:
            if repeat and 0.8 <= i * dt < 0.9:
                d.qpos[2:4] = 0.031 - 0.055 * (t - 0.8)
                d.qvel[2:4] = -0.055
            elif t < 0.7:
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
        memory = net.memory
        nodal, stretch = net.apply(pos, vel, dt)
        d.qfrc_applied[4:] = nodal.ravel()
        stored = net.law.energy(stretch, memory).sum()
        kinetic = 0.5 * (mass[:, None] * vel**2).sum()
        energy = stored + kinetic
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
                i * dt,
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
                stored,
                kinetic,
                np.linalg.norm(pos[net.poles[0]] - pos[net.poles[1]]),
                velocity[2] * f[1, 1] + velocity[3] * (-f[2, 1]),
                vel.ravel() @ d.qfrc_constraint[4:],
            ]
        )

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
        np.maximum(0, np.diff(a[-round(0.5 / dt) :, 5])).sum(),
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
        header="t,gap,left,right,width,energy,sum_force,sum_torque,memory_norm,max_signed_det,cx,cy,cz,stored,kinetic,pole_distance,jaw_reaction_power,material_contact_power",
    )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    audit()
    for force in (False, True):
        test(out, force)
