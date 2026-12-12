"""Recompute diagnostics from unmodified numeric files."""

import json
import sys
from pathlib import Path

import numpy as np

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)


def interval(a, start, end):
    return a[(a[:, 0] >= start) & (a[:, 0] < end)]


def work(raw, dt, start, end):
    sample = raw[(raw[:, 2] > 0) & (raw[:, 0] * dt >= start) & (raw[:, 0] * dt < end)]
    power = (sample[:, 26:28] * sample[:, 32:34]).sum(1)
    displacement = (sample[:, 26:28] * sample[:, 38:40]).sum(1)
    weights = sample[:, 25]
    norm = np.linalg.norm

    def avg(x):
        return np.sum(x * weights) / weights.sum()

    times = sample[:, 0].astype(int)
    loads = np.bincount(times, weights)
    vt = norm(sample[:, 32:34], axis=1)
    slip = (
        np.divide(
            np.bincount(times, weights * vt),
            loads,
            out=np.zeros_like(loads),
            where=loads > 0,
        ).sum()
        * dt
    )
    tang = norm(sample[:, 26:28], axis=1)
    return {
        "W": np.maximum(0, -power).sum() * dt,
        "positive_J": np.maximum(0, power).sum() * dt,
        "positive_rows": int((power > 0).sum()),
        "Wdx": np.maximum(0, -displacement).sum(),
        "slip_mm": slip * 1000,
        "vt_mm_s": avg(vt) * 1000,
        "Tnorm": tang.sum() * dt / (end - start),
        "normal_tilt_deg": avg(
            np.degrees(np.arccos(np.clip(abs(sample[:, 17]), 0, 1)))
        ),
        "cap_ratio": tang.sum() / np.sum(weights * sample[:, 40]),
    }


def report(root):
    trials = root / "trials"
    model = KelvinSLS(1000, 0.06, ConstitutiveParameters(0.5, 0.2, 0.03, 2.7, 0.1))
    stats = {}
    for file in sorted(trials.glob("*.npz")):
        name = file.stem
        meta = json.loads(file.with_suffix(".json").read_text())
        mode, level, dt = meta["mode"], meta["level"], meta["dt"]
        data = np.load(file)
        a = data["rows"]
        assert np.isfinite(a).all()
        t = a[:, 0]
        s = {
            "step_s_per_s": meta["step_s"] / meta["sim_s"],
            "rtf": meta["sim_s"] / meta["step_s"],
            "wall_s_per_s": meta["wall_s"] / meta["sim_s"],
            "compile_ms": meta["compile_s"] * 1000,
            "minvol": a[:, 30].min(),
            "max_force_residual": np.linalg.norm(a[:, 41:44], axis=1).max(),
            "max_torque_residual": np.linalg.norm(a[:, 44:47], axis=1).max(),
            "end_W": a[-1, 40],
            "end_F": a[-1, 35],
            "end_support": a[-1, 37],
        }
        bilateral = np.min(a[:, 33:35], axis=1) > 0
        compression = np.maximum(0.051 - a[:, 36], 0) * bilateral
        normal = np.cumsum((compression / (0.05 * 0.1)) ** 2.7) * dt
        np.savez_compressed(
            trials.parent / f"{name}-exposure.npz",
            time=t + dt,
            normal_proxy=normal,
            work=a[:, 40],
        )
        if mode == "free":
            s.update(
                gravity=a[:, 25].mean(),
                max_g_error=abs(a[:, 25] + 9.81).max(),
                max_contacts=a[:, 47].max(),
            )
        if mode == "support":
            u = interval(a, 0.35, 0.5)
            s.update(
                up=u[:, 37].mean(),
                support_sd=u[:, 37].std(),
                height=u[:, 28].mean(),
                end_speed=np.linalg.norm(a[-1, 20:23]),
            )
        if mode == "hold":
            u = interval(a, 0.55, 0.65)
            state = WorkpieceState()
            for row in a:
                r = model.at_compression(state, 0.051 - row[36], dt)
                state = r.state
                if abs(row[0] - 0.35) < 1e-9:
                    s.update(early=row[35], sls_early=r.force)
                if abs(row[0] - 0.649) < 1e-9:
                    s.update(sls_late=r.force)
            s.update(
                left=u[:, 33].mean(),
                right=u[:, 34].mean(),
                mean=u[:, 35].mean(),
                sd=u[:, 35].std(),
                k=u[:, 35].mean() / level,
                width=u[:, 27].mean(),
                gap=u[:, 36].mean(),
                peak=a[:, 35].max(),
                end_width=a[-1, 27],
                min_N=u[:, 33:35].min(),
            )
        if mode == "force":
            u = interval(a, 0.55, 0.75)
            transient = interval(a, 0.35, 0.75)
            outside = np.flatnonzero(abs(transient[:, 35] - level) > 0.05 * level)
            s.update(
                left=u[:, 33].mean(),
                right=u[:, 34].mean(),
                avg=u[:, 35].mean(),
                maxerr=abs(u[:, 35] - level).max(),
                overshoot=max(0.0, transient[:, 35].max() - level),
                settle_s=(int(outside[-1]) + 1) * dt if outside.size else 0.0,
                loss=int((u[:, 33:35] <= 0).any(axis=1).sum()),
                saturation=int(
                    (
                        (abs(a[:, 50:52]) >= 10 - 1e-10).any(axis=1) | (a[:, 52] > 0)
                    ).sum()
                ),
            )
            state = WorkpieceState()
            for row in a:
                if row[35] > 0:
                    r = model.at_force(state, float(row[35]), dt)
                    state = r.state
                    if min(abs(row[0] - 0.55), abs(row[0] - 0.749)) < 1e-9:
                        s[str(round(row[0], 3))] = [
                            0.051 - row[36],
                            r.nominal_compression,
                        ]
        if mode == "traction":
            raw = data["raw"]
            mu = meta["settings"].get("mu", 0.4)
            u = interval(a, 0.8, 0.95)
            lift = interval(a, 0.65, 0.95)
            s.update(
                mean_F=u[:, 35].mean(),
                left=u[:, 33].mean(),
                right=u[:, 34].mean(),
                gap=u[:, 36].mean(),
                width=u[:, 27].mean(),
                support_min=lift[:, 37].min(),
                support=u[:, 37].mean(),
                peak_lift_mm=(lift[:, 19] - lift[0, 19]).max() * 1000,
                jaw_rise_mm=(lift[-1, 6] - lift[0, 6]) * 1000,
                max_rotation_deg=np.degrees(lift[:, 29].max()),
                traction=u[:, 38].mean(),
                ideal=2 * mu * u[:, 35].mean(),
                loss=int((lift[:, 33:35] <= 0).any(axis=1).sum()),
            )
            for label, start, end in [
                ("stick", 0.55, 0.65),
                ("slide", 0.8, 0.95),
                ("up", 0.65, 0.95),
            ]:
                part = work(raw, dt, start, end)
                part["ideal_J"] = (
                    2
                    * mu
                    * interval(a, start, end)[:, 35].mean()
                    * part["slip_mm"]
                    * 0.001
                )
                np.testing.assert_allclose(
                    part["W"],
                    interval(a, start, end)[:, 39].sum() * dt,
                    atol=1e-12,
                    rtol=0,
                )
                s[label] = part
        if mode == "transport":
            u = interval(a, 0.65, 1.65)
            lost = u[(u[:, 33:35] <= 0).any(axis=1)]
            s.update(
                peak_z=u[:, 19].max(),
                peak_acc=np.max(abs(u[:, 13:15]), axis=0).tolist(),
                end_COM=a[-1, 17:20].tolist(),
                max_relative_x=abs(u[:, 17] - u[:, 5]).max(),
                relative_z_range=np.ptp(u[:, 19] - u[:, 6]),
                first_loss=float(lost[0, 0]) if len(lost) else None,
                mean_F=u[:, 35].mean(),
                min_side=u[:, 33:35].min(),
                min_support=u[:, 37].min(),
                normal_proxy=normal[-1],
            )
        stats[name] = s
    (root / "metrics.json").write_text(json.dumps(stats, indent=2, allow_nan=False))
    return stats


if __name__ == "__main__":
    report(Path(sys.argv[1]))
