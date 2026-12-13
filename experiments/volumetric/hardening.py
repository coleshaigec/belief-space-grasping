# pyright: reportAttributeAccessIssue=false
"""WB1.3 synthetic interface, mass, withdrawal and cost comparisons only."""

import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from solid import NAMES, PATH, M, reset, xml

from adaptive_grasping.mechanics import frictional_power
from adaptive_grasping.trajectory import Quintic


def lump(vertices, elements, density, total=None):
    corners = vertices[elements]
    volumes = np.linalg.det(corners[:, 1:] - corners[:, :1]) / 6
    if (
        not np.isfinite(volumes).all()
        or (volumes == 0).any()
        or not 0 < density < np.inf
    ):
        raise ValueError("Invalid mesh or density")
    masses = np.zeros(len(vertices))
    np.add.at(masses, elements, np.abs(volumes[:, None]) * density / 4)
    if total is not None:
        if not 0 < total < np.inf:
            raise ValueError("Invalid mass")
        masses *= total / masses.sum()
    return masses, volumes


def build(
    root,
    name,
    n=3,
    dof="full",
    weighted=False,
    jaw=0.4,
    support=0.4,
    dt=0.0005,
    height=0.0205,
    external_bonds=False,
    cradle=None,
    scale=1.0,
    scenario=None,
):
    tree = ET.fromstring(xml(n=n, dof=dof, dt=dt, z=height))
    if external_bonds:
        flex = tree.find(".//flexcomp")
        assert flex is not None
        native = flex.find("elasticity")
        assert native is not None
        flex.remove(native)
    for geom in tree.iter("geom"):
        key = geom.get("name")
        if key in NAMES:
            geom.attrib.update(
                priority="2",
                friction=f"{support if key == 'table' else jaw} 0 0",
                solref=".003 1",
                solimp=".98 .99 .001",
            )
    if scenario is not None:
        g = scenario.geometry
        scale = g.a / 0.03
        if not np.allclose(
            [g.b, g.c, g.mass],
            [0.025 * scale, 0.02 * scale, M * scale**3],
            atol=0,
            rtol=1e-12,
        ):
            raise ValueError("Expected similar ellipsoid at nominal density")
        fruit = tree.find(".//flexcomp")
        assert fruit is not None
        fruit.set("pos", " ".join(map(str, scenario.position)))
        fruit.set("quat", " ".join(map(str, scenario.orientation_wxyz)))
    if scale != 1:
        flex = tree.find(".//flexcomp")
        assert flex is not None
        flex.set(
            "spacing",
            " ".join(str(float(x) * scale) for x in flex.attrib["spacing"].split()),
        )
        flex.set("mass", str(M * scale**3))
    if cradle:
        from adaptive_grasping.simulation.cradle import install

        install(tree, cradle)
    text = ET.tostring(tree, encoding="unicode")
    begin = perf_counter()
    spec = mj.MjSpec.from_string(text)
    m = spec.compile()
    d = mj.MjData(m)
    reset(m, d)
    tetra = m.flex_elem.reshape(-1, 4)
    masses, volumes = lump(d.flexvert_xpos, tetra, 1000, M * scale**3)
    if weighted:
        if dof != "full":
            raise ValueError("Nodal lumping requires full DOFs")
        for idx, mass in zip(m.flex_vertbodyid, masses, strict=True):
            spec.body(m.body(int(idx)).name).mass = float(mass)
        m = spec.compile()
        d = mj.MjData(m)
        reset(m, d)
        np.testing.assert_allclose(
            m.body_mass[m.flex_vertbodyid], masses, rtol=1e-13, atol=0
        )
    ids = m.flex_vertbodyid if dof == "full" else m.flex_nodebodyid
    assert np.array_equal(m.body_dofadr[ids], np.arange(4, m.nv, 3))
    w = m.body_mass[ids]
    np.testing.assert_allclose(m.dof_M0[4:], np.repeat(w, 3), rtol=1e-11, atol=0)
    times = perf_counter() - begin
    com = w @ d.xpos[ids] / w.sum()
    delta = d.xpos[ids] - com
    second = delta.T @ (delta * w[:, None])
    inertia = np.linalg.eigvalsh(np.eye(3) * np.trace(second) - second)
    oracle = (
        M * np.array([0.025**2 + 0.02**2, 0.03**2 + 0.02**2, 0.03**2 + 0.025**2]) / 5
    )
    info = {
        "compile_s": times,
        "nv": m.nv,
        "n": n,
        "dof": dof,
        "weighted": weighted,
        "dt": dt,
        "jaw": jaw,
        "support": support,
        "mass": w.sum(),
        "com": com.tolist(),
        "inertia": inertia.tolist(),
        "inertia_error": (inertia / (oracle * scale**5) - 1).tolist(),
        "signed_volume": [volumes.min(), volumes.max(), volumes.sum()],
        "rigid": [[x, int(m.geom(x).priority[0]), *m.geom(x).friction] for x in NAMES],
        "flex": [int(m.flex_priority[0]), *m.flex_friction[0]],
    }
    if scenario is not None:
        from dataclasses import asdict

        info["scenario"] = asdict(scenario)
        info["initial_contacts"] = d.ncon
        np.testing.assert_allclose(com, scenario.position, atol=1e-12)
    if root is not None:
        (root / f"{name}.xml").write_text(text)
        np.savez_compressed(
            root / f"{name}-mesh.npz",
            ids=ids,
            mass=w,
            xyz=d.xpos[ids],
            tetra=tetra,
            volumes=volumes,
        )
    return m, d, ids, w / w.sum(), info


def reactions(m, d, v, detail, diagnostic=None):
    rv = np.empty(d.nefc)
    mj.mj_mulJacVec(m, d, rv, v)
    sums = np.zeros((3, 3))
    force = np.empty(6)
    powers = []
    raw = []
    slip = load = 0.0
    found = []
    for j, c in enumerate(d.contact):
        if (
            c.geom[0] < 0
            or c.geom[1] != -1
            or c.flex[1] != 0
            or c.flex[0] != -1
            or c.dim != 3
        ):
            raise ValueError("Unexpected pair")
        k = c.efc_address
        if k < 0:
            continue
        name = m.geom(int(c.geom[0])).name
        side = 0 if name.startswith("cradle_") else NAMES.index(name)
        mj.mj_contactForce(m, d, j, force)
        frame = c.frame.reshape(3, 3)
        f = frame.T @ force[:3]
        vel = rv[k : k + 3]
        sums[side] += f
        if diagnostic is not None and force[0] > 0:
            diagnostic[side, 0] += force[0]
            diagnostic[side, 1] += force[0] * np.hypot(*vel[1:])
            diagnostic[side, 2] += max(0.0, -np.dot(force[1:3], vel[1:]))
            if name.startswith("cradle_"):
                diagnostic[0, 3] += f[2]
        if force[0] > 0:
            found.append((side, c.friction[0]))
        if side:
            powers.append((f.tolist(), (frame.T @ vel).tolist(), frame[0].tolist()))
            slip += force[0] * np.hypot(*vel[1:])
            load += force[0]
        if detail:
            raw.append(
                [
                    j,
                    side,
                    *c.geom,
                    *c.flex,
                    *c.elem,
                    *c.vert,
                    *c.pos,
                    *frame[0],
                    *force[:3],
                    *f,
                    *vel,
                    c.friction[0],
                ]
            )
    return sums, frictional_power(powers), slip / load if load else 0.0, found, raw


def trial(root, name, action, detail=True, **kw):
    if kw.get("cradle"):
        raise ValueError("Cradle actions require guarded qualify.run")
    m, d, ids, weights, s = build(root, name, **kw)
    dt = m.opt.timestep
    transport = action == "transport"
    release = {
        "normal": 0.75,
        "approach": 5.35,
        "traction": 1.25,
        "transport": 1.7,
        "support": 0.5,
    }[action]
    end = release + 1.05 if action != "support" else release
    half = 0.027
    abort = None
    miss = 0
    latched = False
    hold = (0.0, 0.05)
    baseline = None
    skin = 0.051
    hist = []
    raw = []
    geometries = []
    seen = set()
    total = power = exposure = step_s = contact_s = 0.0
    digest = hashlib.sha256()
    peak = 0.0
    com = forces = q = None
    F = gap = 0.0
    start = perf_counter()
    for i in range(round(end / dt)):
        t = i * dt
        x, z = 0.0, 0.05
        if action == "traction":
            z += 0.01 * (np.clip(t - 0.65, 0, 0.30) - np.clip(t - 0.95, 0, 0.30))
        if transport:
            x, z = PATH.timed(float(np.clip(t - 0.65, 0, 1)), Quintic(1.0)).position
        if abort is not None:
            x, z = hold
        elapsed = t - release
        target = (
            (1.5 if transport else 0.35)
            * np.clip((t - 0.25) / 0.1, 0, 1)
            * np.clip(1 - elapsed / 0.1, 0, 1)
        )
        if action == "support":
            target = 0.0
        if action == "approach":
            if elapsed < 0:
                half = (0.10 - 0.053 * np.clip((t - 2.5) / 2.65, 0, 1)) / 2
            target = 0.0
        if elapsed >= 0.6:
            z += 0.055 * Quintic(0.25)(min(elapsed - 0.6, 0.25))[0]
        d.ctrl[:] = [x, z, half, half]
        q = d.qpos[:4].copy()
        v = d.qvel.copy()
        begin = perf_counter()
        mj.mj_step(m, d)
        step_s += perf_counter() - begin
        if d.warning.number.any() or not np.isfinite(d.qacc).all():
            raise RuntimeError((name, t))
        begin = perf_counter()
        forces, power, slip, active, records = reactions(m, d, v, detail)
        contact_s += perf_counter() - begin
        seen.update(active)
        left, right = forces[1, 1], -forces[2, 1]
        F = (left + right) / 2
        span = np.ptp(d.flexvert_xpos, axis=0)
        com = weights @ d.xpos[ids]
        gap = q[2] + q[3]
        if baseline is None and min(left, right) > 1e-6:
            baseline = span[1]
        loss = min(left, right) <= 1e-6
        proxy = (
            max(0.0, baseline - span[1]) if baseline is not None and not loss else 0.0
        )
        exposure += dt * (proxy / 0.005) ** 2.7
        total += dt * power
        peak = max(peak, F)
        digest.update(d.ctrl.tobytes())
        digest.update(d.qpos.tobytes())
        digest.update(d.qvel.tobytes())
        if detail:
            hist.append(
                [
                    t,
                    *d.ctrl,
                    *q,
                    *v[:4],
                    *d.qacc[:4],
                    *com,
                    *span,
                    left,
                    right,
                    F,
                    forces[0, 2],
                    forces[1:, 2].sum(),
                    slip,
                    power,
                    total,
                    proxy,
                    exposure,
                    target,
                    skin - gap,
                    0.05 - gap,
                    len(records),
                    int(loss),
                    d.flexvert_xpos[:, 2].max(),
                    *d.actuator_force,
                ]
            )
            raw.extend([[i, *row] for row in records])
            if i % round(0.02 / dt) == 0:
                geometries.append(d.flexvert_xpos.copy())
        if action == "support":
            continue
        if transport and elapsed < 0:
            latched |= min(left, right) > 0.5
            miss = miss + 1 if loss else 0
            if (latched and miss * dt >= 0.003) or (not latched and t >= 0.64):
                release = abort = t + dt
                hold = (float(q[0]), float(q[1]))
        if abort is not None or elapsed >= 0.1:
            half = min(0.05, half + 0.06 * dt)
        elif t >= 0.25 and action != "approach":
            rate = np.clip(0.12 * (F - target), -0.045, 0.045)
            if transport and latched and loss:
                rate = max(rate, 0.0)
            half = np.clip(half + dt * rate / 2, 0.021, 0.05)
    wall = perf_counter() - start
    assert com is not None and forces is not None and q is not None
    assert all(
        abs(mu - (s["support"] if side == 0 else s["jaw"])) < 1e-12 for side, mu in seen
    )
    s.update(
        action=action,
        mode="diagnostic" if detail else "lean",
        active=sorted(seen),
        release_s=release,
        abort=abort,
        sim_s=end,
        step_s=step_s,
        contact_s=contact_s,
        loop_s=wall,
        rtf=end / wall,
        history=digest.hexdigest(),
        normal=exposure,
        work=total,
        peak=peak,
        final_com=com.tolist(),
        final_gap=gap,
        final_N=F,
        final_support=forces[0, 2],
        clearance=q[1] - 0.035 - d.flexvert_xpos[:, 2].max(),
    )
    begin = perf_counter()
    if detail:
        np.savez_compressed(
            root / f"{name}.npz", rows=hist, contacts=raw, geometry=geometries
        )
    dest = root / f"{name}.json"
    dest.write_text(json.dumps(s, indent=2, allow_nan=False))
    s["serialize_s"] = perf_counter() - begin
    dest.write_text(json.dumps(s, indent=2, allow_nan=False))
    print(
        name,
        s["active"],
        s["abort"],
        com,
        F,
        s["final_support"],
        s["work"],
        wall,
        flush=True,
    )
    return s


def masses(root):
    v = np.array([[0.0, 0, 0], [0.01, 0, 0], [0, 0.01, 0], [0, 0, 0.06], [0, 0, -0.06]])
    for cells, expected in [
        ([[0, 1, 2, 3]], [0.00025] * 4 + [0]),
        ([[0, 1, 2, 3], [0, 2, 1, 4]], [0.0005] * 3 + [0.00025] * 2),
    ]:
        result, vol = lump(v, np.array(cells), 1000)
        print("P2", vol, result, result.sum())
        np.testing.assert_allclose(result, expected, atol=1e-15, rtol=0)
    for n in (3, 5):
        for weighted in (False, True):
            name = f"mass-{n}-{int(weighted)}"
            m, d, _, w, s = build(root, name, n=n, weighted=weighted, height=0.1)
            a = []
            for _ in range(100):
                mj.mj_step(m, d)
                assert not d.ncon
                a.append(w @ d.qacc[4:].reshape(-1, 3))
            s["gravity_error"] = abs(np.array(a) - [0, 0, -9.81]).max()
            print(name, s)
            (root / f"{name}.json").write_text(json.dumps(s, indent=2))


def main(out):
    out.mkdir(exist_ok=False)
    masses(out)
    trial(out, "onset", "approach")
    trial(out, "normal", "normal")
    trial(out, "jaw20", "traction", jaw=0.2)
    trial(out, "support20", "traction", support=0.2)
    trial(out, "failed", "transport", jaw=0.1)
    for kind, args in [
        ("coarse", {}),
        ("half", {"dt": 0.00025}),
        ("lumped", {"weighted": True}),
        ("linear", {"n": 5, "dof": "trilinear"}),
        ("quadratic", {"n": 5, "dof": "quadratic"}),
        ("fine", {"n": 5}),
    ]:
        if kind not in ("half", "lumped"):
            trial(out, kind + "-support", "support", **args)
        for action in ("traction", "transport"):
            key = f"{kind}-{action}"
            opts = {**args, "jaw": 0.6 if action == "transport" else 0.4}
            a = trial(out, key, action, **opts)
            if kind == "coarse":
                b = trial(out, key + "-lean", action, False, **opts)
                for field in (
                    "history",
                    "abort",
                    "work",
                    "normal",
                    "final_com",
                    "final_N",
                    "final_support",
                ):
                    assert a[field] == b[field], field
                print("P9 exact", key)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
