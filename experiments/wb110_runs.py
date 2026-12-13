"""WB1.10 approved contrasts. Run from repository root with the locked interpreter."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def plans():
    source = Path("configs/wb19b-candidate.json")
    fine = json.loads(Path("configs/wb19b-refine.json").read_text())[
        "observation_partitions"
    ]
    variants = {
        "nominal": {},
        "cost15": {"cost": 0.15},
        "cost80": {"cost": 0.8},
        "overhead05": {"overhead": 0.5},
        "overhead12": {"overhead": 12.0},
        "independent": {},
    }
    for name in ("nominal", "cost80"):
        variants[name + "-fine"] = {**variants[name], "observation_partitions": fine}
    for name in ("nominal", "cost80"):
        for seed in (19131, 110031, 110032):
            variants[f"{name}-128-{seed}"] = {
                **variants[name],
                "calibration": {"count": 128, "seed": seed, "synthetic": False},
            }
    for name, changes in variants.items():
        cfg = json.loads(source.read_text())
        cfg.update(changes)
        cfg["label"] = "WB1.10 approved stylized study / " + name
        if name == "independent":
            cfg["prior"]["r"] = 0
        yield name, cfg


def run(pair):
    name, cfg = pair
    path = Path("configs/wb110", name + ".json")
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        assert json.loads(path.read_text()) == cfg
    else:
        path.write_text(json.dumps(cfg, indent=2) + "\n")
    out = Path(sys.argv[1], "mac", name)
    if out.exists():
        raise FileExistsError(out)
    print("start", name, flush=True)
    subprocess.run(
        [sys.executable, "experiments/production_experiment.py", str(path), str(out)],
        stdout=subprocess.DEVNULL,
        check=True,
    )
    print("complete", name, flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as workers:
        jobs = list(plans())
        for phase in (jobs[:6], jobs[6:8], jobs[8:]):
            list(workers.map(run, phase))
