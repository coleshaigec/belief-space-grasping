"""Diagnose partition refinement at the identical main-run opportunity cost."""

import json
import sys
from collections import Counter
from pathlib import Path
from runpy import run_path
from time import perf_counter

import numpy as np

r = run_path("experiments/production_experiment.py")
root = Path(sys.argv[1])
for base in ("nominal", "cost80"):
    matrices = []
    rho = json.loads((root / "mac" / base / "production-experiment.json").read_text())[
        "adaptive_rho"
    ]
    for tag in (base, base + "-fine"):
        cfg = r["load_config"](Path("configs/wb110", tag + ".json"))
        inputs = r["build_inputs"](cfg, Path(cfg["transport_artifact"]))
        policy = r["adaptive_policy"](inputs, rho)
        states = r["initial_states"](inputs)
        start = perf_counter()
        q = np.stack([policy.decide(s)[1] for s in states])
        elapsed = (perf_counter() - start) / len(states)
        matrices.append(q)
        residual = q.max(1).mean() - rho * cfg["overhead"]
        print(
            tag,
            "common rho",
            rho,
            "root residual",
            residual,
            "best indices",
            Counter(q.argmax(1).tolist()),
            "seconds per decision",
            elapsed,
        )
        if tag == base:
            assert abs(residual) < 1e-10
    effect = matrices[1] - matrices[0]
    print("mean delta by root action", effect.mean(0))
    assert np.allclose(effect[:, :7], 0, rtol=0, atol=1e-12) and effect.min() > -1e-12
