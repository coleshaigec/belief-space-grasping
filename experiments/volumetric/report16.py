"""Summarize WB1.6a measured histories, no plant integration here."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)


def angle(a, b):
    return np.degrees(
        (Rotation.from_rotvec(a[3:6]) * Rotation.from_rotvec(b[3:6]).inv()).magnitude()
    )


def replay_step(model, state, left, right, dt):
    """A telemetry row describes the start of its integration interval."""
    if min(left, right) <= 1e-6:
        return model.recover(state, dt), 0.0
    force = (left + right) / 2
    return model.at_force(state, force, dt).state, force / model.stiffness + state.x


def summarize(path):
    s = json.loads(path.read_text())
    dt = s["dt"]
    mu = s["jaw"]
    raw = np.load(path.with_suffix(".npz"))
    audit = np.load(path.with_suffix(".audit.npz"))
    stats = audit["stats"]
    rows = raw["rows"]
    snap = audit["snap"]
    scale = (s["mass"] / (0.02 * 0.025 * 0.03 * 4 * np.pi / 3 * 1000)) ** (1 / 3)
    diameter = 0.05 * scale
    model = KelvinSLS(s["k"], diameter, ConstitutiveParameters(1, 0.2, 0, 2.7, 0.1))
    state = WorkpieceState()
    result = {
        "scale": scale,
        "clearance": float(audit["clearance"]),
        "ready": audit["ready"].tolist(),
        "support_work": float(stats[:, 0, 2].sum() * dt),
        "actions": [],
    }
    for j, step in enumerate(s["steps"]):
        mask = rows[:, 1] == j
        r = rows[mask]
        a = stats[mask]
        t = r[:, 2]
        act = step["action"]
        prior = state
        history = []
        for left, right in r[:, 11:13]:
            state, delta = replay_step(model, state, left, right, dt)
            history.append(delta)
        start = snap[2 * j]
        settled = snap[1]
        pre = snap[2 * j + 1]
        info = {
            **step,
            "x_scalar": prior.x,
            "scalar_normal": state.normal_exposure - prior.normal_exposure,
            "end_x_scalar": state.x,
            "support_work": a[:, 0, 2].sum() * dt,
            "active_support_min": r[t >= 0.25, 13].min(),
            "unsupported_active_times": t[(t >= 0.25) & (r[:, 13] <= 0)]
            if act != "P"
            else [],
            "min_support": r[:, 13].min(),
            "peak_z": r[:, 23].max(),
            "end_jaws": r[-1, 11:13].tolist(),
            "peak_force": r[:, 11:13].max(),
            "support_at_release": r[
                round({"P": 1.70, "N": 0.75, "T": 1.25}[act] / dt), 13
            ],
        }
        if act == "P":
            info.update(
                displacement=start[:3] - snap[0, :3],
                rotation_deg=angle(start, snap[0]),
                settled_shift=pre[:3] - settled[:3],
                settled_rotation_deg=angle(pre, settled),
                rotation_vector=start[3:6],
                velocity=start[6:9],
                omega=start[9:12],
                q=start[12:16],
                dq=start[16:20],
                settled_gap=pre[14] + pre[15],
                pre_support=r[round(0.25 / dt) - 1, 13],
                pre_jaws=r[round(0.25 / dt) - 1, 11:13],
                pad_force=a[round(0.25 / dt) - 1, 0, 3],
                pre_ln=r[0, 17],
                pre_ls=r[0, 18],
                memory=start[20:],
                airborne_max_support=r[(t >= 0.85) & (t < 1.45), 13].max(),
                screen=bool(
                    step["abort"] is None
                    and abs(step["com"][0] - 0.30) < 0.055
                    and r[:, 23].max() > 0.10
                    and step["support"] > 0
                    and abs(r[-1, 11:13]).max() < 1e-8
                ),
            )
        else:
            window = (t >= 0.6) & (t < 0.65) if act == "N" else (t >= 0.75) & (t < 0.85)
            gap = diameter + 0.001 - r[:, 5] - r[:, 6]
            info.update(
                gap_compression=gap[window].mean(),
                pole=r[window, 16].mean(),
                scalar=np.mean(np.asarray(history)[window]),
                mean_force=r[window, 11:13].mean(),
                mean_vertical=r[window, 14].mean(),
                ideal_vertical=2 * mu * r[window, 11:13].mean(),
            )
        if act == "T":
            up = (t >= 0.65) & (t < 0.95)
            loads = a[up, 1:, 0]
            products = a[up, 1:, 1]
            slip = np.divide(
                products, loads, out=np.zeros_like(products), where=loads > 0
            )
            info.update(
                min_up_support=r[up, 13].min(),
                up_com_change=np.ptp(r[up, 23]),
                command=r[round(0.95 / dt), 8] - r[round(0.65 / dt), 8],
                actual_stroke=r[round(0.95 / dt), 4] - r[round(0.65 / dt), 4],
                distance=slip.sum(0) * dt,
                coulomb=mu * products.sum() * dt,
                numerical=r[up, 19].sum() * dt,
                up_support_work=a[up, 0, 2].sum() * dt,
                command_work=mu * loads.sum(1).mean() * 0.003,
                min_load=loads.min(),
                max_load=loads.max(),
            )
        result["actions"].append(info)
    return result


if __name__ == "__main__":
    base = Path(sys.argv[1])
    out = {p.stem: summarize(p) for p in sorted((base / "run").glob("*.json"))}
    (base / "evidence" / "physical.json").write_text(
        json.dumps(out, default=lambda x: x.tolist(), allow_nan=False, indent=2)
    )
