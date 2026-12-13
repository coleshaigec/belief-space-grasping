"""Generate only unmatched, full-size matched experiments. Preserve references."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from wb111_design import config, principal, worker

folder = Path("configs/wb112")
root = Path("outputs/wb112")


def design():
    params = principal()
    for n in ["A3", "B3", "A3F25", "B1F25", "A3F50"]:
        for cost in [0, 0.25]:
            yield n + "-f" + str(int(100 * cost)), params[n], cost, 0
    for n in ["B3", "B1F25", "A3F25"]:
        for cost, drop in [(0.5, 0.25), (0.5, 0.5), (0.25, 0.25), (0, 0.5)]:
            yield (
                n + "-f" + str(int(100 * cost)) + "d" + str(int(100 * drop)),
                params[n],
                cost,
                drop,
            )
    for n in ["B3", "B1", "A3"]:
        for k in [3, 5, 6, 7, 9, 10, 11]:
            yield n + "-l" + str(k), {**params[n], "l": k / 8}, 0.5, 0
    for k, n in zip([0.25, 0.5, 1.5], ["B3F25", "B3F50", "B3F150"], strict=True):
        for cost, drop in [(0, 0), (0.5, 0.5)]:
            yield n + ("-f0" if cost == 0 else "-f50d50"), params[n], cost, drop
    for suffix, extra in [
        ("t05", {"t": 0.5}),
        ("t15", {"t": 1.5}),
        ("t30", {"t": 3}),
        ("h05", {"h": 0.5}),
        ("h12", {"h": 12}),
        ("low", {"u": 0, "k": 0}),
        ("mid", {"u": "M", "k": "M"}),
        ("s05", {"s": 0.5}),
        ("s20", {"s": 2}),
    ]:
        for n in ["B1F25", "A3F25"]:
            yield n + "-" + suffix, {**params[n], **extra}, 0.5, 0


def launch(cases):
    jobs = []
    for n, c in cases.items():
        target = folder / (n + ".json")
        if target.exists():
            assert json.loads(target.read_text()) == c
        else:
            target.write_text(json.dumps(c, indent=2))
        path = root / "runs" / n
        if (path / "production-experiment.json").exists():
            old = json.loads((path / "production-experiment.json").read_text())[
                "config"
            ]
            assert dict(old, policies=c["policies"]) == c
        else:
            jobs.append((c, path))
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(worker, jobs))


if __name__ == "__main__":
    launch(
        {
            n: dict(config(n, **p), label="WB1.12 " + n, cost=f, drop_cost=d)
            for n, p, f, d in design()
        }
    )
