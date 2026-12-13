# pyright: reportAttributeAccessIssue=false
"""WB1.4 synthetic continuous action sequences. No production classifier."""

import json
import sys
from pathlib import Path
from time import perf_counter as clock

import mujoco as mj
import numpy as np
from hardening import build, reactions
from solid import PATH

from adaptive_grasping.bonds import Network, pole_shortening
from adaptive_grasping.simulation.cradle import PRECLOSURE, Cradle, clearance
from adaptive_grasping.trajectory import Quintic


def check_step(d, guard, net, nodal, t):
    # MuJoCo can reset controls after an unstable step. Preserve the primary failure.
    if (
        d.warning.number.any()
        or not np.isfinite(d.qacc).all()
        or not np.isfinite(nodal).all()
    ):
        raise ArithmeticError(
            f"unstable at {t=} warnings={d.warning.number.tolist()} edge_k={net.law.k} peak_force={np.max(abs(nodal))}"
        )
    if guard:
        guard.monitor(d)


def engaged(left, right, command):
    return min(left, right) >= 0.85 * command and command > 0


def return_ready(net, m, d, half, dt, guard, duration):
    minimum = float("inf")
    for i in range(round(duration / dt)):
        t = i * dt
        u = Quintic(duration * 0.6)(min(t, duration * 0.6))[0]
        v = Quintic(duration * 0.4)(max(0, t - duration * 0.6))[0]
        x, z = 0.30 * (1 - u), 0.105 - 0.055 * v
        if guard:
            guard.command(d, x, z, 2 * half + (PRECLOSURE - 2 * half) * v)
        else:
            d.ctrl[:] = (
                x,
                z,
                half + (0.027 - half) * v,
                half + (0.027 - half) * v,
            )
        pos = net.rest + d.qpos[4:].reshape(-1, 3)
        d.qfrc_applied[4:] = net.apply(pos, d.qvel[4:].reshape(-1, 3), dt)[0].ravel()
        mj.mj_step(m, d)  # pyright: ignore[reportAttributeAccessIssue]
        check_step(d, guard, net, d.qfrc_applied[4:], t)
        minimum = min(minimum, clearance(d.ctrl[1], d.qpos[1]))
        if any(c.geom[0] >= 0 and c.geom[1] >= 0 for c in d.contact):
            raise ValueError("robot contact")
    return d.qpos[:4].copy(), minimum


def run(
    out,
    name,
    actions="P",
    mu=0.6,
    k=1000.0,
    probe=0.35,
    dt=0.00025,
    n=3,
    detail=True,
    gamma=1.0,
    tau=0.2,
    damping=0.25,
    initial_gap_command=0.054,
    diagnostic=None,
    apparatus=None,
    rest=0.0,
    terminal_force=1.5,
    traction=None,
    probe_opening=PRECLOSURE,
):
    start = clock()
    options = diagnostic.options if diagnostic else (apparatus or {})
    m, d, ids, w, s = build(
        out if detail else None,
        name,
        n=n,
        jaw=mu,
        dt=dt,
        weighted=True,
        external_bonds=True,
        **options,
    )
    assert m.nflexstiffness == 0 and m.flex_edgestiffness[0] == 0
    scenario = options.get("scenario")
    width = 2 * scenario.geometry.b if scenario else 0.05 * options.get("scale", 1.0)
    net = Network(d.flexvert_xpos, m.flex_edge, k, gamma, tau, damping)
    s.update(
        actions=actions,
        k=k,
        probe=probe,
        traction=traction,
        terminal_force=terminal_force,
        probe_opening=probe_opening,
        gamma=gamma,
        tau=tau,
        damping=damping,
        edge_k=net.law.k,
        setup=clock() - start,
        detail=detail,
    )
    records = []
    frames = []
    ticks = 0
    ln = ls = physics = internal = contact = 0.0
    guard = Cradle(m) if options.get("cradle") else None
    if guard:
        initial_gap_command = PRECLOSURE
    half = initial_gap_command / 2
    s["initial_gap_command"] = initial_gap_command
    steps = []
    time = clock()
    for idx, act in enumerate(actions):
        if diagnostic:
            diagnostic.boundary(net, d, w)
        if guard and act in ("N", "T"):
            half = probe_opening / 2
        if guard and act == "P":
            half = PRECLOSURE / 2
        release = {"P": 1.70, "N": 0.75, "T": 1.25}[act]
        end = release + (1.05 if act == "P" else 0.38 + rest)
        lost = 0
        latched = False
        abort = None
        hold = (0.0, 0.05)
        before = ln, ls
        initial = float(np.linalg.norm(net.memory))
        F = 0.0
        forces = None
        for i in range(round(end / dt)):
            t = i * dt
            if diagnostic and i == round(0.25 / dt):
                diagnostic.boundary(net, d, w)
            x, z = 0.0, 0.05
            if act == "P":
                x, z = PATH.timed(float(np.clip(t - 0.65, 0, 1)), Quintic(1.0)).position
            if act == "T":
                z += 0.01 * (np.clip(t - 0.65, 0, 0.30) - np.clip(t - 0.95, 0, 0.30))
            if abort is not None:
                x, z = hold
            elapsed = t - release
            target = (
                (
                    terminal_force
                    if act == "P"
                    else traction
                    if act == "T" and traction is not None
                    else probe
                )
                * min(1.0, max(0.0, (t - 0.25) / 0.1))
                * min(1.0, max(0.0, 1 - elapsed / 0.1))
            )
            if abort is not None:
                target = 0.0
            if act == "P" and elapsed >= 0.6:
                z += 0.055 * Quintic(0.25)(min(elapsed - 0.6, 0.25))[0]
            if guard:
                guard.command(d, x, z, 2 * half)
            else:
                d.ctrl[:] = x, z, half, half
            q = d.qpos[:4].copy()
            v = d.qvel.copy()
            begin = clock()
            pos = net.rest + d.qpos[4:].reshape(-1, 3)
            nodal, _ = net.apply(pos, v[4:].reshape(-1, 3), dt)
            d.qfrc_applied[4:] = nodal.ravel()
            shortening = pole_shortening(pos, net.poles, width)
            internal += clock() - begin
            begin = clock()
            mj.mj_step(m, d)
            check_step(d, guard, net, nodal, t)
            physics += clock() - begin
            begin = clock()
            if diagnostic:
                stats = np.zeros((3, 4))
                forces, power, slip, _, _ = reactions(m, d, v, False, stats)
                diagnostic.sample(stats, z, q[1])
            else:
                forces, power, slip, _, _ = reactions(m, d, v, False)
            contact += clock() - begin
            left, right = forces[1, 1], -forces[2, 1]
            F = (left + right) / 2
            loss = min(left, right) <= 1e-6
            if not loss:
                ln += dt * (shortening / (width * 0.1)) ** 2.7
            ls += dt * power
            if detail:
                records.append(
                    [
                        ticks * dt,
                        idx,
                        t,
                        *q,
                        *d.ctrl,
                        left,
                        right,
                        forces[0, 2],
                        forces[1:, 2].sum(),
                        slip,
                        shortening,
                        ln,
                        ls,
                        power,
                        target,
                        *(w @ d.xpos[ids]),
                        np.linalg.norm(net.memory),
                        *d.qacc[:2],
                    ]
                )
                if ticks % round(0.02 / dt) == 0:
                    frames.append(d.qpos.copy())
            ticks += 1
            if act == "P" and elapsed < 0:
                latched |= engaged(left, right, terminal_force)
                lost = lost + 1 if loss else 0
                if (latched and lost * dt >= 0.003) or (not latched and t >= 0.64):
                    release = abort = t + dt
                    hold = (q[0], q[1])
            if abort is not None or elapsed >= 0.1:
                half = min(0.05 if act == "P" else 0.030, half + 0.06 * dt)
            elif t >= 0.25:
                rate = max(-0.045, min(0.045, 0.12 * (F - target)))
                if latched and loss:
                    rate = max(0.0, rate)
                half = min(0.05, max(0.021, half + dt * rate / 2))
        assert forces is not None
        com = w @ d.xpos[ids]
        steps.append(
            {
                "action": act,
                "duration": end,
                "start_memory": initial,
                "normal": ln - before[0],
                "work": ls - before[1],
                "abort": abort,
                "com": com.tolist(),
                "support": forces[0, 2],
                "jaw": F,
            }
        )
    final = np.concatenate([d.qpos, d.qvel, net.memory, [ln, ls]])
    if diagnostic:
        diagnostic.boundary(net, d, w)
    ready = []
    minimum = float("inf")
    if (diagnostic or guard) and actions[-1] == "P" and d.qpos[0] > 0.25:
        duration = options["cradle"]["return_duration"] if guard else 1.0
        ready, minimum = return_ready(net, m, d, half, dt, guard, duration)
        s["return_seconds"] = round(duration / dt) * dt
    if guard:
        s["minimum_clearance"] = guard.minimum
    if diagnostic:
        diagnostic.finish(ready, minimum)
    s.update(
        loop=clock() - time,
        physics=physics,
        internal=internal,
        contact=contact,
        steps=steps,
        ln=ln,
        ls=ls,
    )
    begin = clock()
    if detail:
        np.savez_compressed(
            out / (name + ".npz"), rows=records, frames=frames, final=final
        )
    p = out / (name + ".json")
    p.write_text(json.dumps(s, allow_nan=False))
    s["serialization"] = clock() - begin
    p.write_text(json.dumps(s, indent=2, allow_nan=False))
    print(name, steps[-1], s["loop"], flush=True)
    return final


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir()
    if len(sys.argv) > 2:
        run(out, "transport", dt=0.0005)
        run(out, "traction", "T", 0.4, dt=0.0005)
    else:
        for act in ("P", "NP", "TP", "NNP"):
            run(out, act, act)
        run(out, "loss", mu=0.1)
        for mu in (0.2, 0.4):
            for probe in (0.2, 0.35):
                for k in (750.0, 1250.0):
                    run(out, f"T-{mu}-{probe}-{k}", "T", mu, k, probe)
        run(out, "half", dt=0.000125)
        run(out, "quarter", dt=0.0000625)
        run(out, "fine", n=5, dt=0.0000625)
