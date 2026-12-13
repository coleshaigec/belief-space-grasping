"""Inspect old and randomized trajectories without changing any trial labels."""

import json
import sys
from pathlib import Path

import numpy as np
from report16 import replay_step
from scipy.spatial.transform import Rotation

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)


def report(path):
    m = json.loads(path.read_text())
    a = np.load(path.with_suffix(".audit.npz"))
    rows = np.load(path.with_suffix(".npz"))["rows"]
    sc = m.get("scenario")
    width = 2 * sc["geometry"]["b"] if sc else 0.05
    dt = m["dt"]
    sls = KelvinSLS(m["k"], width, ConstitutiveParameters(1, 0.2, 0, 2.7, 0.1))
    state = WorkpieceState()
    print(
        path.stem,
        "width mm,mass g,contacts",
        width * 1000,
        m["mass"] * 1000,
        m.get("initial_contacts"),
    )
    if sc:
        rot = Rotation.from_quat(np.roll(sc["orientation_wxyz"], -1))
        mesh = np.load(path.with_name(path.stem + "-mesh.npz"))
        local = rot.inv().apply(mesh["xyz"] - sc["position"])
        np.testing.assert_allclose(
            np.ptp(local, axis=0),
            [2 * sc["geometry"][k] for k in "abc"],
            rtol=0,
            atol=1e-12,
        )
        np.testing.assert_allclose(
            mesh["mass"].sum(), sc["geometry"]["mass"], rtol=0, atol=1e-12
        )
        assert m["initial_contacts"] == 0 and a["clearance"] > 0
        assert np.all(np.diff(rows[:, 17:19], axis=0) >= 0)
        snap = a["snap"][1]
        print(
            "initial",
            np.array(sc["position"]) * 1000,
            rot.as_rotvec(),
            "seated",
            snap[:3] * 1000,
            (Rotation.from_rotvec(snap[3:6]) * rot).as_rotvec(),
            "clearance mm",
            a["clearance"] * 1000,
        )
    for j, step in enumerate(m["steps"]):
        r = rows[rows[:, 1] == j]
        t = r[:, 2]
        on = np.min(r[:, 11:13], axis=1) > 1e-6
        print(
            step["action"],
            "duration,actual load,first,last,final jaw,start memory,opening",
            len(t) * dt,
            on.sum() * dt,
            t[on][[0, -1]] if on.any() else None,
            step["jaw"],
            step["start_memory"],
            r[round(0.25 / dt), 5:7].sum(),
        )
        if sc:
            assert abs(len(t) * dt - step["duration"]) < 1e-12
            assert np.all(r[t < 0.25, 11:13] < 1e-6)
            assert np.all(r[t >= t[-1] - 0.02, 11:13] < 1e-6)
            if j:
                assert step["start_memory"] > 0
        if step["action"] == "P":
            print(
                "abort,peak COM z,final COM,return",
                step["abort"],
                r[:, 23].max(),
                step["com"],
                m.get("return_seconds", 0),
            )
            continue
        if step["action"] == "T":
            assert np.all(r[(t >= 0.65) & (t < 1.25), 13] > 0)
            w = (t >= 0.65) & (t < 0.95)
            assert r[w, 19].sum() > 0
            print(
                "at onset, max consecutive nonbilateral ms, slip while bilateral mm",
                on[w][0],
                max(map(len, "".join("1" if x else "0" for x in on[w]).split("1")))
                * dt
                * 1000,
                r[w & on, 15].sum() * dt * 1000,
            )
            print(
                "stroke bilateral,min support,slip mm,work,mean loads,abs tangential",
                on[w].mean(),
                r[w, 13].min(),
                r[w, 15].sum() * dt * 1000,
                r[w, 19].sum() * dt,
                r[w, 11:13].mean(0),
                abs(r[w, 14]).mean(),
            )
        if step["action"] == "N":
            predicted = []
            for left, right in r[:, 11:13]:
                state, delta = replay_step(sls, state, left, right, dt)
                predicted.append(delta)
            w = (t >= 0.6) & (t < 0.65)
            assert on[w].all()
            if on[w].all():
                physical = width + 0.001 - r[w, 5:7].sum(1).mean()
                pred = np.mean(np.array(predicted)[w])
                print(
                    "N bilateral loads,physical,pole,replay,error mm",
                    r[w, 11:13].mean(0),
                    1000 * np.array([physical, r[w, 16].mean(), pred, pred - physical]),
                )
            else:
                print("N invalid bilateral fraction", on[w].mean())


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        report(Path(arg))
