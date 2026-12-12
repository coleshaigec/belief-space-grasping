# pyright: reportAttributeAccessIssue=false
"""Check late free rolling after support and release using recorded position controls."""

import sys
from pathlib import Path

import mujoco as mj
import numpy as np
from solid import contacts, reset


def tail(root, name, wide=False):
    directory = root / "trials"
    m = mj.MjModel.from_xml_path(str(directory / f"{name}.xml"))
    d = mj.MjData(m)
    reset(m, d)
    rows = np.load(directory / f"{name}.npz")["rows"]
    for r in rows:
        np.testing.assert_allclose(d.qpos[:4], r[5:9], rtol=0, atol=1e-12)
        d.ctrl[:] = r[1:5]
        mj.mj_step(m, d)
    samples = []
    for _ in range(4000):
        if wide:
            d.ctrl[2:] = np.minimum(0.05, d.ctrl[2:] + 0.00002)
        q, v = d.qpos.copy(), d.qvel.copy()
        mj.mj_step(m, d)
        assert not d.warning.number.any()
        forces, _, _, _ = contacts(m, d, v, d.qpos - q, 0)
        samples.append(
            [
                d.time - m.opt.timestep,
                *d.flexvert_xpos.mean(0),
                *v[4:].reshape(-1, 3).mean(0),
                forces[0, 2],
                forces[1, 1],
                -forces[2, 1],
                *np.ptp(d.flexvert_xpos, axis=0),
            ]
        )
    if wide:
        name += "-wide"
    a = np.array(samples)
    print(
        name,
        "last",
        a[-1],
        "mean support last .25s",
        a[-500:, 7].mean(),
        "max final .25s speed",
        np.linalg.norm(a[-500:, 4:7], axis=1).max(),
        "xy range",
        np.ptp(a[:, 1:3], axis=0),
    )
    np.savetxt(
        root / f"{name}-tail.csv",
        a,
        delimiter=",",
        header="t,x,y,z,vx,vy,vz,support,left,right,span_x,span_y,span_z",
    )


if __name__ == "__main__":
    for name in ("support", "transport-0.6"):
        tail(Path(sys.argv[1]), name, "--wide" in sys.argv)
