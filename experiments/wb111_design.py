"""Explicit treatment inventory. Common principal controls appear once."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from wb111 import run

root = Path("outputs/wb111")
folder = Path("configs/wb111")
low = np.array([0.025, 0.15, 0.65, 0.15, 0.025])
mid = np.array([0.1, 0.2, 0.4, 0.2, 0.1])
high = np.full(5, 0.2)


def config(
    name,
    k=1,
    u=1,
    r=-0.6,
    d=(0, 0.4),
    b=1,
    e=1,
    h=4,
    t=0,
    s=1,
    l=1,
    v=(0.6, 0.2, 0.05),
    small=False,
    fine=False,
    seed=111031,
):
    c = json.loads(Path("configs/wb110/nominal.json").read_text())
    c.update(
        label="WB1.11 " + name,
        grasp_required=True,
        noncontact=t,
        overhead=h,
        policies=["P0", "P1", "P2", "P3", "P4"],
    )
    c["calibration"].update(seed=117031 if small else seed, count=6 if small else 128)
    c["evaluation"].update(seed=117032 if small else 111032, count=24 if small else 512)

    def p(a):
        return mid if a == "M" else (1 - a) * low + a * high

    c["prior"].update(joint=np.outer(p(k), p(u)).round(15).tolist(), r=r)
    c["prior"]["damage"].update(low=d[0], high=d[1])
    c["mechanics"].update(beta=b, eta=10 * e)
    for key in ["normal", "traction"]:
        c[key]["covariance"] = (np.array(c[key]["covariance"]) * s**2).tolist()
    c["tiers"].update(
        d1=round(0.2 * l, 12),
        d2=round(0.4 * l, 12),
        d3=round(0.6 * l, 12),
        v2=v[0],
        v3=v[1],
        v4=v[2],
    )
    if fine:
        c["observation_partitions"] = json.loads(
            Path("configs/wb110/nominal-fine.json").read_text()
        )["observation_partitions"]
    return c


def principal():
    params = {
        "A3": {},
        "A1": {"k": 0, "u": 0},
        "A2": {"k": "M", "u": "M"},
        "A4": {"k": 0},
        "A5": {"u": 0},
        "A1zero": {"k": 0, "u": 0, "r": 0},
        "A3zero": {"r": 0},
        "B1": {"d": (0, 0.2)},
        "B3": {"d": (0.2, 0.6)},
        "C1": {"b": 0.5, "e": 0.5},
        "C3": {"b": 2, "e": 2},
        "C4": {"b": 2, "e": 0.5},
        "C5": {"b": 0.5, "e": 2},
        "D05": {"h": 0.5},
        "D12": {"h": 12},
        "T05": {"t": 0.5},
        "T15": {"t": 1.5},
        "T30": {"t": 3},
        "E05": {"s": 0.5},
        "E20": {"s": 2},
        "A1T15": {"k": 0, "u": 0, "t": 1.5},
        "A1T30": {"k": 0, "u": 0, "t": 3},
    }
    for q in ["B1", "B3", "A3"]:
        for l, tag in [(0.25, "25"), (0.5, "50"), (1.5, "150")]:
            params[q + "F" + tag] = dict(**params[q], l=l)
    params.update(mild={"v": (0.85, 0.6, 0.3)}, severe={"v": (0.35, 0.1, 0.01)})
    for q in ["B1", "B3"]:
        for z in ["C1", "C3"]:
            params[q + z] = dict(**params[q], **params[z])
    return params


def point(m, x, y) -> dict:
    if m == "A":
        return {"k": x, "u": x, "t": y}
    if m == "B":
        return {"k": x, "u": x, "l": y}
    if m == "C":
        return {"l": x, "d": (round(y - 0.1, 12), round(y + 0.1, 12))}
    if m == "D":
        return {"b": x, "e": x, "l": y}
    return {"s": x, "t": y}


def maps():
    a = np.linspace(0, 1, 7).tolist()
    l = [0.25, 0.375, 0.5, 0.75, 1, 1.25, 1.5]
    t = np.linspace(0, 3, 7).tolist()
    z = np.linspace(0.5, 2, 7).tolist()
    jobs = {}
    cache = {}
    coords = []
    for m, (xs, ys) in zip(
        "ABCDE",
        [(a, t), (a, l), (l, np.linspace(0.1, 0.5, 7).tolist()), (z, l), (z, t)],
        strict=True,
    ):
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                c = config("", small=True, **point(m, x, y))
                name = cache.setdefault(json.dumps(c), f"M{m}{j}{i}")
                c["label"] += name
                jobs[name] = c
                coords.append([m, x, y, name])
    (folder / "coordinates.json").write_text(json.dumps(coords, indent=1))
    return jobs


def worker(args):
    c, path = args
    run(c, path)


def batch(group, jobs, base=root):
    pending = []
    for name, c in jobs.items():
        path = base / group / name
        f = folder / (name + ".json")
        if f.exists():
            assert json.loads(f.read_text()) == c, name
        else:
            f.write_text(json.dumps(c, indent=2))
        if (path / "production-experiment.json").exists():
            old = json.loads((path / "production-experiment.json").read_text())[
                "config"
            ]
            assert dict(old, policies=c["policies"]) == c
        else:
            pending.append((c, path))
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(worker, pending))


if __name__ == "__main__":
    for group in sys.argv[1:]:
        jobs = (
            maps()
            if group == "maps"
            else {n: config(n, **p) for n, p in principal().items()}
        )
        batch(group, jobs)
