# pyright: reportAttributeAccessIssue=false

from contextlib import redirect_stdout
from io import StringIO
from statistics import median
from time import perf_counter

import mujoco as mj
import numpy as np

with redirect_stdout(StringIO()):
    from probe import MU, model

m = model(False)
for load in (0.6, 0.8, 1.0):
    d = mj.MjData(m)
    m.dof_frictionloss[1] = MU * 2.0
    d.qfrc_applied[1] = load
    for _ in range(500):
        mj.mj_step(m, d)
    print(
        "proxy sliding",
        "load",
        load,
        "constraint",
        d.qfrc_constraint[1],
        "displacement",
        d.qpos[1],
        "velocity",
        d.qvel[1],
    )
    if load > 0.8:
        assert np.isclose(d.qfrc_constraint[1], -0.8) and d.qvel[1] > 0.9
    if load < 0.8:
        assert np.isclose(d.qfrc_constraint[1], -load, rtol=1e-6) and d.qvel[1] < 0.01

d = mj.MjData(m)
for name, operation in [
    ("compile + allocate", lambda: mj.MjData(model(False))),
    ("reset + restore + forward", lambda: reset(m, d)),
]:
    if name.startswith("reset"):

        def reset(m, d):
            mj.mj_resetData(m, d)
            m.dof_frictionloss[1] = 0
            mj.mj_forward(m, d)

    values = []
    for _ in range(5):
        start = perf_counter()
        for _ in range(300):
            operation()
        values.append((perf_counter() - start) * 1e6 / 300)
    print(name, round(median(values), 2), "us")
