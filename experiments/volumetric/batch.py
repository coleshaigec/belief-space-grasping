"""Bounded synthetic experiments, never used as characterization inputs."""

import sys
from pathlib import Path

import numpy as np
from solid import run


def main(out: Path):
    out.mkdir(exist_ok=False)
    run(out, "free", "free", z=0.10)
    run(out, "support", "support")
    for E in (20000, 40000, 80000):
        for mm in (0.5, 1.0, 2.0):
            run(out, f"hold-{E}-{mm}", "hold", mm * 0.001, E=E)
    run(out, "undamped", "hold", 0.002, damping=0)
    stable = True
    for force in (0.35, 0.65):
        a = run(out, f"force-{force}", "force", force)
        hold = a[(a[:, 0] >= 0.55) & (a[:, 0] < 0.75)]
        stable &= bool(
            np.all(hold[:, 33:35] > 0)
            and np.max(abs(hold[:, 35] - force)) < 0.05
            and a[:, 30].min() > 0
        )
    if stable:
        for mu in (0.2, 0.4):
            for force in (0.2, 0.35):
                run(out, f"traction-{mu}-{force}", "traction", force, mu=mu)
        run(out, "half", "traction", 0.35, dt=0.00025)
        run(out, "fine", "traction", 0.35, n=5)
        run(out, "stiff", "traction", 0.35, E=80000)
        for mu in (0.6, 0.1):
            run(out, f"transport-{mu}", "transport", 1.5, mu=mu)
    else:
        print("Force control gate failed")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
