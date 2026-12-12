"""Matched left-hold replay using the verified scalar integrators."""

import sys
from pathlib import Path

import numpy as np
from memory import test

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)


def compare(path, k):
    a = np.loadtxt(path, delimiter=",")
    dt = float(a[1, 0])
    model = KelvinSLS(k, 0.05, ConstitutiveParameters(1, 0.2, 0, 2, 0.1))
    f = (a[:, 2] + a[:, 3]) / 2
    refs = []
    mat = skin = load = WorkpieceState()
    for row, F in zip(a, f, strict=True):
        active = min(row[2:4]) > 1e-6
        h = model.at_compression(mat, 0.05 - row[15] if active else 0, dt)
        g = model.at_compression(skin, 0.051 - row[1] if active else 0, dt)
        # Sample pre-step forces at the same instant as the measured reaction.
        mf = model.at_compression(mat, 0.05 - row[15] if active else 0, 0).force
        sf = model.at_compression(skin, 0.051 - row[1] if active else 0, 0).force
        refs.append([row[0], F, mf, sf, load.x + max(F, 0) / k, load.x])
        mat, skin = h.state, g.state
        load = model.at_force(load, F, dt).state if F > 0 else model.recover(load, dt)
    r = np.array(refs)
    np.savetxt(
        path.with_suffix(".ref"),
        r,
        delimiter=",",
        header="time,F,material_F,envelope_F,force_delta,force_x",
    )
    for i in [0, round(0.9 / dt)] if a[-1, 0] > 2 else [0]:
        w = slice(i, i + round(0.7 / dt))
        print(
            path.name,
            i,
            "peak physical/material/envelope",
            r[w, 1:4].max(0),
            "late",
            r[i + round(0.69 / dt), 1:4],
            "pole,env,force closure",
            0.05 - a[i + round(0.69 / dt), 15],
            0.051 - a[i + round(0.69 / dt), 1],
            r[i + round(0.69 / dt), 4],
            "recovery pole,x",
            0.05 - a[i + round(0.9 / dt) - 1, 15],
            r[i + round(0.9 / dt) - 1, 5],
        )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir()
    for k, n, force, repeat in [
        (1000, 3, False, True),
        (1000, 3, True, False),
        (500, 3, False, False),
        (1500, 3, False, False),
        (1000, 5, False, False),
    ]:
        try:
            test(out, force, k, repeat=repeat, n=n)
        except RuntimeError as exc:
            if n != 5 or str(exc) != "solver warning":
                raise
            print("Invalid fine trial", exc)
            continue
        for p in out.glob("*.csv"):
            if not p.with_suffix(".ref").exists():
                compare(p, k)
