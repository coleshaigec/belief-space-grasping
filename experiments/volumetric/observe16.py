"""P5. Contact and command values in a row precede its scalar integration step."""

import json
import math
import sys
from pathlib import Path

import numpy as np

from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)
from adaptive_grasping.simulation.cradle import compression


def audit(root, name, out):
    p = root / name
    info = json.loads(p.with_suffix(".json").read_text())
    rows = np.load(p.with_suffix(".npz"))["rows"]
    dt = info["dt"]
    scalar = KelvinSLS(info["k"], 0.05, ConstitutiveParameters(1, 0.2, 0, 2.7, 0.1))
    measured = command = WorkpieceState()
    error = x = 0.0
    for j, step in enumerate(info["steps"]):
        r = rows[rows[:, 1] == j]
        if step["action"] == "P":
            print(
                name,
                "C4/C5",
                info.get("minimum_clearance"),
                "P opening commanded, actual",
                r[1000, 9:11].sum(),
                r[1000, 5:7].sum(),
                "memory",
                step["start_memory"],
                "Ln,Ls before P",
                r[0, 17:19],
                "seconds",
                r[-1, 0] + dt + 1,
            )
            break
        if step["action"] != "N":
            continue
        replay = []
        for row in r:
            left, right = row[11:13]
            force = (left + right) / 2 if min(left, right) > 1e-6 else 0.0
            target = row[20]
            before = measured.x
            aligned = force / info["k"] + before if force else 0.0
            command_delta = target / info["k"] + command.x if target else 0.0
            command = (
                scalar.at_force(command, target, dt).state
                if target
                else scalar.recover(command, dt)
            )
            if force:
                response = scalar.at_force(measured, force, dt)
                measured = response.state
                after = response.nominal_compression
            else:
                measured = scalar.recover(measured, dt)
                after = 0.0
            x = x * math.exp(-dt / 0.2) + force / info["k"] * (1 - math.exp(-dt / 0.2))
            error = max(error, abs(x - measured.x))
            gap = row[5] + row[6]
            replay.append(
                [
                    row[2],
                    target,
                    left,
                    right,
                    force,
                    gap,
                    compression(gap + 0.012, 0.012, 0.051),
                    row[16],
                    before,
                    command_delta,
                    after,
                    aligned,
                ]
            )
        a = np.array(replay)
        sample = a[(a[:, 0] >= 0.6) & (a[:, 0] < 0.65)]
        mean = sample.mean(0)
        assert error < 1e-14
        print(
            name,
            j,
            "N",
            info["k"],
            "forces",
            mean[1:5],
            "mm gap, envelope, pole, x, command, old, aligned",
            mean[5:] * 1000,
            "bias mm",
            (mean[11] - mean[6]) * 1000,
            "max x error",
            error,
            "bilateral samples",
            np.count_nonzero(sample[:, 4]),
        )
        np.savez_compressed(out / f"{name}-{j}.npz", trace=a)
        print(
            "x before onset,hold,release,recovered (m)",
            a[[1000, 1400, 3000], 8],
            measured.x,
        )


if __name__ == "__main__":
    base = Path(sys.argv[1])
    for case in ("pad_NNP", "flat_NNP"):
        audit(base.parent / "wb16/run", case, base / "evidence")
    for case in ("ready_P", "ready_NNP", "ready_TP", "soft_N", "firm_N"):
        audit(base / "run", case, base / "evidence")
