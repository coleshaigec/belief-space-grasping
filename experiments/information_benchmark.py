"""Synthetic single-transition timings, no simulator or characterization."""

import platform
import statistics
import timeit

import numpy as np
import scipy

from adaptive_grasping.characterization import Grid
from adaptive_grasping.decision import Pricing
from adaptive_grasping.incoming import (
    DamageMarginal,
    Observation,
    Prior,
    Tiers,
    ValueTable,
)
from adaptive_grasping.information import (
    Information,
    Probe,
    ProbeKind,
    Segment,
    keys,
    transition,
)
from adaptive_grasping.mechanics import ConstitutiveParameters
from adaptive_grasping.scenarios import Geometry


def benchmark(n):
    grid = Grid(
        tuple(np.linspace(500, 1000, n)), tuple(np.linspace(0.2, 0.6, n)), (1.0,)
    )
    prior = Prior(
        grid,
        tuple(((1 / n**2,) * n) for _ in range(n)),
        DamageMarginal(0, 0.4, 1, 1),
        0,
    )
    observed = Observation(
        Geometry(0.025, 0.025, 0.025, 0.065), (0, 0, 0.05), (1, 0, 0, 0), prior
    )
    state = Information.initial(observed, 2)
    params = ConstitutiveParameters(1, 0.2, 1, 2, 0.1, 10)
    w = Tiers(1, 0.2, 0.4, 0.6, 0.6, 0.2, 0.05)
    pricing = Pricing(params, w, 0.15, ValueTable(prior, w, 128))
    probe = Probe(ProbeKind.TRACTION, 1)
    history = {key: (Segment(1, 0.2, key[1] * 0.002),) for key in keys(grid)}
    ell = np.log(np.linspace(0.1, 0.9, n * n).reshape(n, n))

    def propagate(s, a, y, h):
        return s.prediction.propagate(history, h, 0.05, params)

    def likelihood(s, a, y, h):
        return grid, ell

    def step():
        return transition(state, probe, 1, 0.2, likelihood, propagate)

    successor = step()
    arrays = (
        successor.belief.log_mass,
        successor.prediction.x,
        successor.prediction.normal,
        successor.prediction.abrasion,
    )
    print("grid", n, n, "state array bytes", sum(a.nbytes for a in arrays))
    for label, operation, reps in (
        ("Bayes", lambda: state.belief.update(grid, ell), 100),
        ("mechanics", lambda: propagate(state, probe, 1, 0.2), 5),
        ("residual", lambda: pricing.residual(successor), 20),
        ("transition", step, 5),
    ):
        operation()
        samples = [
            t * 1e6 / reps for t in timeit.repeat(operation, number=reps, repeat=9)
        ]
        print(
            label,
            "9 batches of",
            reps,
            "median us",
            round(statistics.median(samples), 3),
            "batches",
            np.round(samples, 3).tolist(),
        )


if __name__ == "__main__":
    print(
        platform.platform(),
        platform.python_version(),
        np.__version__,
        scipy.__version__,
    )
    for size in (5, 10, 20):
        benchmark(size)
