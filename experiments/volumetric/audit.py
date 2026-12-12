# pyright: reportAttributeAccessIssue=false
"""Installed API, free motion, reset and local velocity controls."""

import sys
from pathlib import Path

import mujoco as mj
import numpy as np
from solid import reset, xml


def inspect(out):
    schema = mj.mj_printSchema(False, False)
    (out / "schema.txt").write_text(schema)
    print(mj.__version__, dir(mj.MjContact()))
    for key in (
        "mj_flex",
        "mj_contactForce",
        "mj_mulJacVec",
        "mj_mulJacTVec",
        "mj_resetData",
    ):
        print(key, getattr(mj, key).__doc__)
    fixture = xml()
    other = (
        fixture[fixture.index("<flexcomp") : fixture.index("</worldbody>")]
        .replace('name="fruit"', 'name="second"')
        .replace('pos="0 0 0.0205"', 'pos=".0605 0 .0205"')
    )
    pair = fixture.replace("</worldbody>", other + "</worldbody>")
    (out / "pair.xml").write_text(pair)
    m = mj.MjModel.from_xml_string(pair)
    d = mj.MjData(m)
    reset(m, d)
    for c in d.contact:
        if min(c.flex) >= 0:
            print("flex-flex", c)
            break
    else:
        print("No flex pair detected")
    base = xml(n=5, dt=0.00025)
    for name, text in {
        "full": base,
        "linear": base.replace('dof="full"', 'dof="trilinear"'),
        "quadratic": base.replace('dof="full"', 'dof="quadratic"'),
        "radial": base.replace('dof="full"', 'dof="radial"'),
        "internal": base.replace("<contact ", '<contact internal="false" '),
        "implicit": base.replace("discrete", "implicitfast"),
        "euler": base.replace("discrete", "Euler"),
    }.items():
        (out / f"{name}.xml").write_text(text)
        try:
            m = mj.MjModel.from_xml_string(text)
            d = mj.MjData(m)
            reset(m, d)
            print(
                name,
                "nv",
                m.nv,
                "nvtx",
                m.nflexvert,
                "ntet",
                m.nflexelem,
                "mass",
                m.body_mass[7:].sum(),
                "flex arrays",
                [
                    (x, getattr(m, x).shape)
                    for x in dir(m)
                    if x.startswith("flex_") and hasattr(getattr(m, x), "shape")
                ],
            )
            mj.mj_step(m, d, nstep=200)
            print(
                name,
                "50ms span",
                np.ptp(d.flexvert_xpos, axis=0),
                "warnings",
                d.warning.number,
            )
        except ValueError as exc:
            print(name, exc)


def replay(m, d):
    reset(m, d)
    assert not d.qfrc_applied.any() and not d.xfrc_applied.any()
    trace = []
    for _ in range(1000):
        mj.mj_step(m, d)
        trace.append(np.r_[d.qpos, d.qvel, d.qacc, d.ctrl, d.qfrc_constraint])
    return np.array(trace)


def isolation(out):
    a = mj.MjModel.from_xml_string(xml())
    d = mj.MjData(a)
    first = replay(a, d)
    repeat = replay(a, d)
    b = mj.MjModel.from_xml_string(xml(E=20000))
    other = replay(b, mj.MjData(b))
    d.ctrl[:] = 0
    d.qfrc_applied[:] = 1
    d.xfrc_applied[:] = 1
    last = replay(a, d)
    fresh = mj.MjModel.from_xml_string(xml())
    new = replay(fresh, mj.MjData(fresh))
    print(
        "B2 A/repeat B A/fresh",
        *[np.max(abs(first - x)) for x in (repeat, other, last, new)],
    )
    for candidate in (repeat, last, new):
        np.testing.assert_array_equal(first, candidate)
    np.savez_compressed(out / "reset.npz", first=first, other=other, last=last)


def velocities(out):
    m = mj.MjModel.from_xml_string(xml())
    d = mj.MjData(m)
    reset(m, d)
    d.ctrl[2:] = 0.0245
    mj.mj_step(m, d, nstep=600)
    mj.mj_forward(m, d)
    print(
        "B3 fields",
        [
            (x, getattr(d.contact[0], x).shape)
            for x in ("pos", "geom", "vert", "elem", "flex", "frame", "friction")
        ],
    )
    print(d.contact[0])
    print(d.contact[d.ncon - 1])
    assert np.allclose(d.xpos[m.flex_vertbodyid], d.flexvert_xpos)
    saved = []
    for c in d.contact:
        assert c.geom[0] >= 0 and c.geom[1] == -1 and c.flex[1] == 0
        name = m.geom(c.geom[0]).name
        if name == "table" or c.efc_address < 0:
            continue
        k = c.efc_address
        mat = np.zeros((3, m.nv))
        for j in range(3):
            unit = np.zeros(d.nefc)
            unit[k + j] = 1
            mj.mj_mulJacTVec(m, d, mat[j], unit)
        frame = c.frame.reshape(3, 3)
        jac = frame.T @ mat
        weights = np.trace(jac[:, 4:].reshape(3, -1, 3), axis1=0, axis2=2) / 3
        np.testing.assert_allclose(weights.sum(), 1, atol=1e-12, rtol=0)
        ids = m.flex_elem.reshape(-1, 4)[c.elem[1]] if c.elem[1] >= 0 else [c.vert[1]]
        assert set(np.flatnonzero(abs(weights) > 1e-12)) <= set(ids)
        for case in range(4):
            vel = np.zeros(m.nv)
            if case in (1, 2):
                vel[1] = 0.01
            nodes = vel[4:].reshape(-1, 3)
            if case == 2:
                nodes[:, 2] = 0.01
            if case == 3:
                nodes[:, 2] = d.flexvert_xpos[:, 1] * 0.4
            all_rows = np.zeros(d.nefc)
            mj.mj_mulJacVec(m, d, all_rows, vel)
            local = frame.T @ all_rows[k : k + 3]
            expected = weights @ nodes - [0, 0, vel[1]]
            np.testing.assert_allclose(local, expected, atol=1e-12, rtol=0)
            saved.append(
                [
                    case,
                    k,
                    *local,
                    *expected,
                    *nodes.mean(0),
                    np.linalg.norm(weights @ d.flexvert_xpos - c.pos),
                    *weights,
                ]
            )
    data = np.array(saved)
    for case in range(4):
        a = data[data[:, 0] == case]
        print(
            "B4",
            case,
            "min/max vz",
            a[:, 4].min(),
            a[:, 4].max(),
            "max error",
            abs(a[:, 2:5] - a[:, 5:8]).max(),
            "com vz",
            a[0, 10],
            "max radius offset",
            a[:, 11].max(),
        )
    a = data[data[:, 0] == 3]
    assert abs(a[:, 4] - a[:, 10]).max() > 0.005
    np.savetxt(out / "velocity.csv", data, delimiter=",")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    inspect(out)
    isolation(out)
    velocities(out)
