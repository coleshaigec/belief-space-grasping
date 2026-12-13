"""Target optima and adjacent coarse switches, using the same arrival bank."""

import json
from pathlib import Path

from wb112_runs import folder, launch

targets = [
    "B1F25-f25",
    "A3F25-f25",
    "B1F25-f50d50",
    "A3F25-f50d50",
    "B3-f50d50",
    "B3-l3",
    "B3-l11",
    "B1-l3",
    "A3-l5",
    "B1F25-t30",
    "A3F25-t30",
    "B1F25-mid",
    "B1F25-s05",
]
if __name__ == "__main__":
    cuts = json.loads(Path("configs/wb110/nominal-fine.json").read_text())[
        "observation_partitions"
    ]
    jobs = {}
    for name in targets:
        c = json.loads((folder / (name + ".json")).read_text())
        c.update(label=c["label"] + "-fine", observation_partitions=cuts)
        jobs[name + "-fine"] = c
    launch(jobs)
