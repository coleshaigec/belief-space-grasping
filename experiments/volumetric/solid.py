# pyright: reportAttributeAccessIssue=false
"""Disposable free flex solids. No research material calibration."""

import json
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import mujoco as mj
import numpy as np

from adaptive_grasping.mechanics import frictional_power
from adaptive_grasping.scenarios import BankSpec, Population
from adaptive_grasping.simulation.cartesian import Platform, scene_xml
from adaptive_grasping.trajectory import Parabola, Quintic

CFG = json.loads(Path("configs/cartesian-synthetic.json").read_text())
A = BankSpec(Population.parse(CFG["population"]), "evaluation", 505, 1, True).sample(0)
M = A.geometry.mass


def xml(n=3, E=40000, dt=0.0005, mu=0.4, damping=0.001, z=0.0205, dof="full"):
    c = replace(Platform.parse(CFG["platform"]), initial=(0, 0.05, 0.054), dt=dt)
    s = scene_xml(c, A).split('<body name="workpiece"')[0]
    s = (
        s.replace("implicitfast", "discrete")
        .replace(
            "<option ", '<option cone="elliptic" iterations="30" tolerance="1e-10" '
        )
        .replace('name="table"', 'name="table" friction=".4 0 0"')
    )
    s += f"""<flexcomp name="fruit" type="ellipsoid" dim="3" dof="{dof}" count="{n} {n} {n}" spacing="{0.06 / (n - 1)} {0.05 / (n - 1)} {0.04 / (n - 1)}" pos="0 0 {z}" mass="{M}" radius=".0005" rgba=".9 .19 .08 1">
 <contact selfcollide="none" priority="1" friction="{mu} 0 0" solref=".003 1" solimp=".98 .99 .001"/>
 <elasticity young="{E}" poisson=".3" damping="{damping}"/>
 </flexcomp></worldbody>"""
    return s + "<actuator>" + scene_xml(c, A).split("<actuator>")[1]


def reset(m, d):
    mj.mj_resetData(m, d)
    d.ctrl[:] = d.qpos[:4]
    mj.mj_forward(m, d)


PATH = Parabola(**CFG["path"])
RADIUS = 0.0005
NAMES = ["table", "minus_y", "plus_y"]
BASE = 0.051  # full free width with collision skins


def contacts(m, d, v, dq, step):
    """One flex, spin-free XYZ nodal sliders, elliptic 3D contact rows only."""
    relative = np.zeros(d.nefc)
    displacement = np.zeros(d.nefc)
    mj.mj_mulJacVec(m, d, relative, v)
    mj.mj_mulJacVec(m, d, displacement, dq)
    forces = np.zeros((3, 3))
    powers = []
    samples = []
    torque = np.zeros(3)
    for j, c in enumerate(d.contact):
        if c.flex[1] != 0 or c.geom[0] < 0 or c.geom[1] != -1 or c.flex[0] != -1:
            raise ValueError("Expected rigid to flex pair")
        name = m.geom(int(c.geom[0])).name
        side = NAMES.index(name)
        k = c.efc_address
        if k < 0:
            continue
        assert c.dim == 3 and m.opt.cone == mj.mjtCone.mjCONE_ELLIPTIC
        w = np.zeros(6)
        mj.mj_contactForce(m, d, j, w)
        frame = c.frame.reshape(3, 3)
        f = frame.T @ w[:3]
        vel = relative[k : k + 3]
        dr = displacement[k : k + 3]
        world_v = frame.T @ vel
        forces[side] += f
        torque += np.cross(c.pos, f)
        if side:
            powers.append((f.tolist(), world_v.tolist(), frame[0].tolist()))
        samples.append(
            [
                step,
                j,
                side,
                *c.geom,
                *c.flex,
                *c.elem,
                *c.vert,
                k,
                c.dist,
                *c.pos,
                *c.frame,
                *w[:3],
                *f,
                *vel,
                *world_v,
                *dr,
                c.friction[0],
            ]
        )
    return forces, torque, frictional_power(powers), samples


def run(out: Path, name, mode, level=0.0, render=False, **settings):
    text = xml(**settings)
    (out / f"{name}.xml").write_text(text)
    start = perf_counter()
    m = mj.MjModel.from_xml_string(text)
    d = mj.MjData(m)
    reset(m, d)
    compile_s = perf_counter() - start
    assert np.array_equal(m.body_dofadr[m.flex_vertbodyid], np.arange(4, m.nv, 3))
    dt = m.opt.timestep
    rest = d.flexvert_xpos.copy()
    center = rest.mean(0)
    centered = rest - center
    mass = m.body_mass[m.flex_vertbodyid]
    np.testing.assert_allclose(mass, M / len(rest))
    tet = m.flex_elem.reshape(-1, 4)

    def volumes(p):
        corners = p[tet]
        return np.linalg.det(corners[:, 1:] - corners[:, :1]) / 6

    volume = volumes(rest)
    assert np.all(volume != 0)
    second = centered.T @ centered * M / len(rest)
    info = {
        "mode": mode,
        "level": level,
        "settings": settings,
        "dt": dt,
        "vertices": len(rest),
        "elements": len(volume),
        "nv": m.nv,
        "mass": mass.sum(),
        "com": center.tolist(),
        "span": np.ptp(rest, axis=0).tolist(),
        "volume": abs(volume).sum(),
        "inertia": (np.trace(second) - np.diag(second)).tolist(),
        "compile_s": compile_s,
    }
    end = {
        "free": 0.05,
        "support": 0.5,
        "hold": 0.9,
        "traction": 1.5,
        "transport": 1.95,
        "force": 1.0,
    }[mode]
    gap = 0.054
    target = 0.0
    elapsed = 0.0
    raw = []
    rows = []
    snapshots = []
    work = 0.0
    gap_limit = False
    renderer = mj.Renderer(m, height=360, width=640) if render else None
    begin = perf_counter()
    for i in range(round(end / dt)):
        t = i * dt
        x, z = 0.0, 0.05
        close = np.clip((t - 0.25) / 0.10, 0, 1)
        if mode == "hold":
            # prescribe only the jaw coordinates and rates at sample boundaries
            fraction = close - np.clip((t - 0.65) / 0.10, 0, 1)
            gap = 0.054 + fraction * (BASE - level - 0.054)
            speed = (
                (BASE - level - 0.054)
                * 10
                * (int(0.25 <= t < 0.35) - int(0.65 <= t < 0.75))
            )
            d.qpos[2:4] = gap / 2
            d.qvel[2:4] = speed / 2
        if mode in ("traction", "transport", "force"):
            target = level * close
            if mode == "traction":
                z += 0.01 * (np.clip(t - 0.65, 0, 0.30) - np.clip(t - 0.95, 0, 0.30))
            if mode == "transport":
                x, z = PATH.timed(float(np.clip(t - 0.65, 0, 1)), Quintic(1.0)).position
            if mode == "force":
                target *= 1 - np.clip((t - 0.75) / 0.1, 0, 1)
            if mode == "transport":
                target *= 1 - np.clip((t - 1.7) / 0.1, 0, 1)
            if mode == "traction" and t >= 1.25:
                target *= max(0.0, (1.35 - t) / 0.1)
        d.ctrl[:] = [x, z, gap / 2, gap / 2]
        q = d.qpos.copy()
        v = d.qvel.copy()
        start = perf_counter()
        mj.mj_step(m, d)
        elapsed += perf_counter() - start
        if d.warning.number.any() or not np.isfinite(d.qacc).all():
            raise RuntimeError((name, t, d.warning))
        pos = d.flexvert_xpos
        com = pos.mean(0)
        forces, moment, power, records = contacts(m, d, v, d.qpos - q, i)
        if mode == "traction" or i % round(0.005 / dt) == 0:
            raw.extend(records)
        left, right = forces[1, 1], -forces[2, 1]
        F = (left + right) / 2
        if mode in ("traction", "transport", "force") and t >= 0.25:
            rate = np.clip(0.12 * (F - target), -0.045, 0.045)
            if t >= {"force": 0.85, "transport": 1.8, "traction": 1.35}[mode]:
                rate = 0.045
            gap_limit = not 0.01 < gap + rate * dt < 0.13
            gap = float(np.clip(gap + rate * dt, 0.01, 0.13))
        acc = d.qacc[4:].reshape(-1, 3)
        residual = M * (acc.mean(0) - m.opt.gravity) - forces.sum(0)
        torque = M * np.cross(pos - com, acc).mean(0) - (
            moment - np.cross(com, forces.sum(0))
        )
        u, _, vt = np.linalg.svd(centered.T @ (pos - com))
        rot = u @ vt
        angle = np.arccos(np.clip((np.trace(rot) - 1) / 2, -1, 1))
        ratios = volumes(pos) / volume
        work += power * dt
        rows.append(
            [
                t,
                *d.ctrl,
                *q[:4],
                *v[:4],
                *d.qacc[:4],
                *com,
                *v[4:].reshape(-1, 3).mean(0),
                *acc.mean(0),
                *np.ptp(pos, axis=0),
                angle,
                ratios.min(),
                ratios.max(),
                target,
                left,
                right,
                F,
                q[2] + q[3],
                forces[0, 2],
                forces[1:, 2].sum(),
                power,
                work,
                *residual,
                *torque,
                d.ncon,
                *d.actuator_force,
                gap_limit,
            ]
        )
        if i % round(0.01 / dt) == 0:
            snapshots.append(pos.copy())
        if renderer is not None and i % round(0.05 / dt) == 0:
            import matplotlib.pyplot as plt

            renderer.update_scene(d, camera="closeup")
            plt.imsave(out / f"{name}-{round(t / 0.05):03}.png", renderer.render())
    info.update(step_s=elapsed, sim_s=end, wall_s=perf_counter() - begin)
    if renderer is not None:
        renderer.close()
    np.savez_compressed(
        out / f"{name}.npz", rows=rows, raw=raw, snapshots=snapshots, tets=tet
    )
    print(name, info, flush=True)
    (out / f"{name}.json").write_text(json.dumps(info, indent=2))
    return np.array(rows)
