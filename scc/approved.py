"""Stage as shard.py alongside driver.py only for an approved, trusted evaluator."""

import json
import sys
from pathlib import Path
from runpy import run_path


def dispatch(root, out, expected, count, task, image):
    driver = run_path(str(root / "driver.py"))
    raw = (root / "bank.json").read_bytes()
    bank = json.loads(raw)
    if (
        driver["digest"](raw) != expected
        or bank["kind"] != "characterization"
        or bank["image"] != image
        or bank["synthetic"] is not False
        or bank["evaluator_sha256"]
        != driver["digest"]((root / "evaluator.py").read_bytes())
        or bank["driver_sha256"] != driver["digest"]((root / "driver.py").read_bytes())
    ):
        raise ValueError("incompatible characterization inputs")
    evaluate = run_path(str(root / "evaluator.py"))["evaluate"]
    records = driver["process"](raw, expected, out, count, task, evaluate)
    if task and len(records) != len(bank["trials"][task - 1 :: count]):
        raise RuntimeError("Partition completed with invalid attempts")
    return records


if __name__ == "__main__":
    dispatch(
        Path("/input"),
        Path("/output"),
        sys.argv[1],
        int(sys.argv[2]),
        int(sys.argv[3]),
        sys.argv[4],
    )
