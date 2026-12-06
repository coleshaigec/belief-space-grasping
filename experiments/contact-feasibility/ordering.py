"""Bounded synthetic compile/reuse and process-startup microbenchmark."""

# pyright: reportAttributeAccessIssue=false

import multiprocessing as mp
from itertools import product
from time import perf_counter

import mujoco as mj
from series import build, step

from adaptive_grasping.mechanics import WorkpieceState

GRID = tuple(product((0.001, 0.002), (0.2, 0.4), (0.1, 0.5)))


def run_scenario(index, reuse=True):
    mass = 0.002 + 0.001 * index
    model = build(0.00025, mass)
    data = mj.MjData(model)
    results = []
    for ordinal, (closure, friction, load) in enumerate(GRID):
        if not reuse and ordinal:
            model = build(0.00025, mass)
            data = mj.MjData(model)
        mj.mj_resetData(model, data)
        # Both geoms use the same coefficient to avoid mixing-rule ambiguity.
        model.geom_friction[:, 0] = friction
        state = WorkpieceState()
        for _ in range(150):
            state, _, _ = step(model, data, state, closure, tangential=(load, 0.0))
        results.append((tuple(data.qpos), tuple(data.qvel), state))
    return results


if __name__ == "__main__":
    indices = range(12)
    start = perf_counter()
    baseline = [run_scenario(index, reuse=False) for index in indices]
    print("per-trial compile seconds", perf_counter() - start)
    start = perf_counter()
    reused = [run_scenario(index) for index in indices]
    assert reused == baseline
    print("scenario-major serial seconds", perf_counter() - start)
    for workers in (2, 4):
        start = perf_counter()
        with mp.get_context("spawn").Pool(workers) as pool:
            parallel = pool.map(run_scenario, indices)
        assert parallel == baseline
        print("scenario-major spawn workers/seconds", workers, perf_counter() - start)
