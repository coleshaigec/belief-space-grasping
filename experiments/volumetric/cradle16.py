"""Bounded, synthetic WB1.6a qualification. No terminal classifier."""

import json
import math
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from scipy.spatial.transform import Rotation

from adaptive_grasping.trajectory import Quintic

CFG = json.loads(Path("configs/cradle-synthetic.json").read_text())


PLATFORM = json.loads(Path("configs/cartesian-synthetic.json").read_text())["platform"]


def clearance(command_z, actual_z):
    """Check the exercised command domain and conservative lower-plane separation."""
    margin = actual_z - PLATFORM["jaw_half"][2] - CFG["height"]
    if not 0.05 <= command_z <= PLATFORM["z_axis"]["limits"][1] or not margin > 0:
        raise ValueError("Outside verified cradle envelope")
    return margin


def install(tree, c):
    world = tree.find("worldbody")
    table = tree.find(".//geom[@name='table']")
    h = c["height"] / 2
    for axis, (a, b) in enumerate(zip(c["inner"], c["outer"], strict=True)):
        if not 0 < a < b or min(h, c["half_span"]) <= 0:
            raise ValueError("Invalid pad dimensions")
        for sign in (-1, 1):
            pos = [0.0, 0.0, h]
            size = [c["half_span"], c["half_span"], h]
            pos[axis] = sign * (a + b) / 2
            size[axis] = (b - a) / 2
            attr = {
                key: table.attrib[key]
                for key in ("priority", "friction", "solref", "solimp")
            }
            ET.SubElement(
                world,
                "geom",
                name=f"cradle_{axis}_{sign}",
                type="box",
                pos=" ".join(map(str, pos)),
                size=" ".join(map(str, size)),
                rgba=".08 .55 .48 1",
                **attr,
            )


class Audit:
    def __init__(self, out, scale, cradle):
        self.scale = scale
        self.options = {
            "scale": scale,
            "height": 0.02 * scale + 0.0005 + CFG["initial_lift"],
            "cradle": CFG if cradle else None,
            "support": CFG["support_mu"],
        }
        self.out = out
        self.snap = []
        self.samples = []
        self.minimum = math.inf

    def sample(self, stats, command_z, actual_z):
        self.minimum = min(self.minimum, clearance(command_z, actual_z))
        self.samples.append(stats)

    def boundary(self, net, d, w):
        p = net.rest + d.qpos[4:].reshape(-1, 3)
        vel = d.qvel[4:].reshape(-1, 3)
        center = w @ p
        r = p - center
        v = w @ vel
        inertia = np.eye(3) * np.dot(w, (r * r).sum(1)) - r.T @ (w[:, None] * r)
        omega = np.linalg.solve(inertia, w @ np.cross(r, vel - v))
        rot = Rotation.align_vectors(r, net.rest - w @ net.rest, weights=w)[
            0
        ].as_rotvec()
        self.snap.append(
            np.r_[center, rot, v, omega, d.qpos[:4], d.qvel[:4], net.memory]
        )

    def finish(self, net, m, d, w, half, dt):
        self.boundary(net, d, w)
        # Continue open, elevated retreat after the existing terminal interval.
        ready = []
        if self.out.name.endswith("P") and d.qpos[0] > 0.25:
            duration = CFG["return_duration"]
            for i in range(round(duration / dt)):
                t = i * dt
                u = Quintic(duration * 0.6)(min(t, duration * 0.6))[0]
                v = Quintic(duration * 0.4)(max(0, t - duration * 0.6))[0]
                d.ctrl[:] = (
                    0.30 * (1 - u),
                    0.105 - 0.055 * v,
                    half + (0.027 - half) * v,
                    half + (0.027 - half) * v,
                )
                pos = net.rest + d.qpos[4:].reshape(-1, 3)
                d.qfrc_applied[4:] = net.apply(pos, d.qvel[4:].reshape(-1, 3), dt)[
                    0
                ].ravel()
                mj.mj_step(m, d)  # pyright: ignore[reportAttributeAccessIssue]
                if d.warning.number.any() or not np.isfinite(d.qacc).all():
                    raise ArithmeticError("return")
                self.minimum = min(self.minimum, clearance(d.ctrl[1], d.qpos[1]))
                if any(c.geom[0] >= 0 and c.geom[1] >= 0 for c in d.contact):
                    raise ValueError("robot contact")
            ready = d.qpos[:4].copy()
        np.savez_compressed(
            self.out.with_suffix(".audit.npz"),
            snap=self.snap,
            stats=self.samples,
            clearance=self.minimum,
            ready=ready,
        )


if __name__ == "__main__":
    from qualify import run

    root = Path(sys.argv[1])
    for name in sys.argv[2:]:
        prefix, actions = name.split("_")
        scales: dict[str, float] = dict(
            zip(("small", "pad", "large"), CFG["scales"], strict=True)
        )
        scale = scales.get(prefix, 1.0)
        low, high = CFG["traction_mu"]
        mu = {"low": low, "high": high, "flatlow": low, "flathigh": high}.get(
            prefix, 0.6
        )
        rest = CFG["matched_rest"] if prefix == "rest" else 0.0
        if prefix == "match":
            rest = CFG["refined_rest"]
        force = CFG["probe_force"] * (
            math.exp(-CFG["matched_rest"] / 0.2) if prefix == "weak" else 1
        )
        if (root / f"{name}.json").exists():
            raise FileExistsError(name)
        run(
            root,
            name,
            actions,
            mu,
            initial_gap_command=0.06 if prefix == "open" else 0.054,
            probe=force,
            dt=CFG["dt"],
            rest=rest,
            terminal_force=CFG["terminal_force"],
            diagnostic=Audit(root / name, scale, not prefix.startswith("flat")),
        )
