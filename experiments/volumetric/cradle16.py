"""Bounded, synthetic WB1.6a qualification. No terminal classifier."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from adaptive_grasping.simulation.cradle import clearance

CFG = json.loads(Path("configs/cradle-synthetic.json").read_text())


PLATFORM = json.loads(Path("configs/cartesian-synthetic.json").read_text())["platform"]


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

    def finish(self, ready, minimum):
        self.minimum = min(self.minimum, minimum)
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
