"""Local preparation and strict local reduction. No scheduler or SSH access."""

import argparse
import json
import math
import shutil
from dataclasses import asdict
from itertools import product
from pathlib import Path
from runpy import run_path

from adaptive_grasping.characterization import Grid
from adaptive_grasping.delivery import Routes
from adaptive_grasping.economics import Outcome
from adaptive_grasping.scenarios import BankSpec, Population, identity
from adaptive_grasping.transport import Transport

driver = run_path("scc/shard.py")
digest, encode = driver["digest"], driver["encode"]
cfg = json.loads(Path("configs/transport17.json").read_text())
pop = Population.parse(cfg["population"])
grid = Grid(**cfg["grid"])
vol = Path("experiments/volumetric")
copies = {
    "driver.py": Path("scc/shard.py"),
    "shard.py": Path("scc/approved.py"),
    "evaluator.py": vol / "transport17.py",
}
PILOT = (
    (500, 0.2, 1.5),
    (500, 0.6, 0.75),
    (1500, 0.2, 2),
    (1500, 0.6, 1),
    (1000, 0.4, 1.25),
    (1500, 0.6, 1.5),
)


def fingerprint():
    files = [
        Path(p)
        for p in (
            "configs/cradle-synthetic.json",
            "configs/cartesian-synthetic.json",
            "configs/transport17.json",
            "Dockerfile",
            "pyproject.toml",
            "uv.lock",
            "scc/job.sh",
            "scc/submit.sh",
            "scc/transport17.py",
            "scc/approved.py",
            "scc/shard.py",
            "scc/submit17.sh",
        )
    ]
    for folder, pattern in [
        (vol, "*.py"),
        (Path("src/adaptive_grasping"), "*.py"),
    ]:
        files.extend(folder.rglob(pattern))
    return identity({str(p): digest(p.read_bytes()) for p in files})


def candidate(mode, count=None):
    staged = mode in ("first10", "next10")
    options = (
        cfg["principal" if staged else mode]
        if mode != "repair"
        else dict(cfg["pilot"], tasks=1, cap=1, seconds=180)
    )
    if staged:
        if count is not None:
            raise ValueError("Fixed 20-workpiece split")
        options = dict(options, tasks=150, cap=16, seconds=480)
    n = options["count"] if count is None else count
    if n < options["count"]:
        raise ValueError("Cannot shrink candidate bank")
    spec = BankSpec(pop, "characterization", options["seed"], n, False)
    scenarios = [asdict(spec.sample(i)) for i in range(n)]
    bank = {"metadata": spec.metadata, "scenarios": scenarios}
    if (
        len(
            {
                identity([s["geometry"], s["position"], s["orientation_wxyz"]])
                for s in scenarios
            }
        )
        != n
    ):
        raise ValueError("Replicated physical workpieces")
    cells = (
        list(product(grid.stiffness, grid.friction, grid.force))
        if mode == "principal" or staged
        else PILOT
    )
    cases = [(cell, "") for cell in cells]
    if mode in ("pilot", "repair"):
        cases.extend([(PILOT[0], "T"), (PILOT[-1], "T")])
    version = fingerprint()
    trials = []
    for s in scenarios:
        for cell, h in cases:
            params = {"scenario": s, "cell": list(cell), "history": h}
            trials.append({"id": identity([version, params]), "params": params})
    if mode == "repair":
        params = dict(trials[1]["params"], cell=[500, 0.6, 0.5])
        trials = [
            trials[2],
            trials[9],
            {"id": identity([version, params]), "params": params},
        ]
    if staged:
        split = 10 * len(cells)
        trials = trials[:split] if mode == "first10" else trials[split:]
    return {
        "mode": mode,
        "kind": "characterization",
        "synthetic": False,
        "implementation": version,
        "bank_id": identity(bank),
        "workpieces": bank,
        "trials": trials,
        "limits": options,
        "driver_sha256": digest(copies["driver.py"].read_bytes()),
        "evaluator_sha256": digest(copies["evaluator.py"].read_bytes()),
    }


def write(path, data):
    with path.open("xb") as f:
        f.write(encode(data))


def bind(root, mode, image):
    if len(image) != 64 or any(x not in "0123456789abcdef" for x in image):
        raise ValueError("Expected reviewed SIF SHA256")
    data = candidate(mode)
    if (root / "candidate.json").read_bytes() != encode(data):
        raise ValueError("Candidate or source changed")
    folder = root / "input"
    folder.mkdir()
    (root / "output").mkdir()
    for name, path in copies.items():
        shutil.copyfile(path, folder / name)
    write(folder / "bank.json", dict(data, image=image))
    lines = [f"{digest(p.read_bytes())}  {p.name}\n" for p in sorted(folder.iterdir())]
    (folder / "inputs.sha256").write_text("".join(lines))
    print("bound bank", digest((folder / "bank.json").read_bytes()))


def row(params, result):
    d = result["diagnostics"]
    returned = d["returned"]
    if (
        identity(result["scenario"]) != identity(params["scenario"])
        or result["id"] != params["scenario"]["scenario_id"]
        or result["history"] != list(params["history"])
        or result["cell"] != list(params["cell"])
        or result["outcome"] not in ("SUCCESS", "FAILED", "DROP")
        or type(returned) is not bool
        or result["simulated"] != (3.75 if returned else 2.75)
        or d["clearance"] <= 0
        or (
            d["final_support"] <= 0
            and not (
                result["outcome"] == "DROP"
                and d.get("workspace_escape") is True
                and d["loss"]
                and d["final_com"][2] < 0
            )
        )
        or d["force_target"] != result["cell"][2]
        or any(
            not math.isfinite(result[k]) or result[k] < 0
            for k in ("x", "normal", "work")
        )
        or ("duration" in result)
        or (
            result["outcome"] == "SUCCESS"
            and (
                not returned
                or not d["intended_release"]
                or d["loss"]
                or d["misplaced"]
                or d["lift_s"] is None
            )
        )
        or ((result["outcome"] == "FAILED") != (d["lift_s"] is None))
    ):
        raise ValueError("Incompatible physical result")
    encode(result)
    return result


def artifact(bank, records, routes):
    if (
        bank["mode"] != "principal"
        or bank["synthetic"] is not bank["workpieces"]["metadata"]["synthetic"]
        or len(records) != len(bank["trials"])
    ):
        raise ValueError("Principal coverage required")
    domain = {
        "population": asdict(pop),
        "grid": asdict(grid),
        "opening": 0.06,
        "min_z": 0.05,
        "implementation": bank["implementation"],
        "apparatus": json.loads(Path("configs/cartesian-synthetic.json").read_text())[
            "platform"
        ],
        "cradle": json.loads(Path("configs/cradle-synthetic.json").read_text()),
        "mesh": "WB1.4 3x3x3 full, lumped generalized bonds",
        "dt": 0.00025,
        "protocol": "qualify.run P only, 85% bilateral admission, gamma=1 tau=.2 damping=.25",
        "outcome_definition": "delivery.classify v2",
        "work_definition": "integrated numerical jaw friction J",
        "image": bank["image"],
    }
    rows = []
    failures = {cell: 0 for cell in product(grid.stiffness, grid.friction, grid.force)}
    for trial, r in zip(bank["trials"], records, strict=True):
        if r["history"] or r["x"] != 0:
            raise ValueError("Principal trials require unprobed arrival")
        row(trial["params"], r)
        duration = routes.seconds(
            Outcome[r["outcome"]], r["simulated"], r["diagnostics"]["returned"]
        )
        rows.append(dict(r, duration=duration))
        failures[tuple(r["cell"])] += int(r["outcome"] != "SUCCESS")
    n = len(bank["workpieces"]["scenarios"])
    result = {
        "domain": domain,
        "source": "synthetic" if bank["synthetic"] else "production",
        "schema": "population-joint-v1",
        "complete": True,
        "synthetic": bank["synthetic"],
        "namespace": "characterization",
        "bank_id": bank["bank_id"],
        "seed": bank["workpieces"]["metadata"]["seed"],
        "trial_ids": [s["scenario_id"] for s in bank["workpieces"]["scenarios"]],
        "records": rows,
        "counts": [
            {"cell": list(cell), "N": n, "B": b, "p_fail": b / n}
            for cell, b in failures.items()
        ],
        "routes": asdict(routes),
        "run_sha256": identity(bank),
    }
    pin = identity(result)
    Transport(result, grid, pop, source=result["source"], expected_digest=pin)
    return result


def merge(root, mode, image, routes):
    data = dict(candidate(mode), image=image)
    raw = encode(data)
    if (root / "input/bank.json").read_bytes() != raw:
        raise ValueError("Wrong image, bank or implementation")
    out = root / "output"
    aggregate = out / "aggregate.json"

    staged = mode in ("first10", "next10")
    invalid_paths = sorted(out.glob("invalid-*"))
    if not staged and (
        invalid_paths or len(list(out.glob("part-*"))) != len(data["trials"])
    ):
        raise ValueError("Invalid or incomplete physical coverage")
    if staged:
        valid_count = len(list(out.glob("part-*")))
        require_count = len(data["trials"]) - len(invalid_paths)
        if valid_count != require_count:
            raise ValueError("Invalid or incomplete staged physical coverage")

    def missing(_):
        raise ValueError("Missing physical trial")

    if not aggregate.exists() and not staged:
        driver["process"](raw, digest(raw), out, data["limits"]["tasks"], 0, missing)
    # Re-validate every part on repeated aggregation as well.
    chunks = []
    for task in range(1, data["limits"]["tasks"] + 1):
        chunks.extend(
            driver["process"](
                raw, digest(raw), out, data["limits"]["tasks"], task, missing
            )
        )
    chunks.sort(key=lambda x: x["key"]["index"])
    if len(list(out.glob("part-*"))) != len(chunks):
        raise ValueError("Unexpected shards or corrupt aggregate")
    if not staged and aggregate.read_bytes() != encode(
        {"data": chunks, "sha256": identity(chunks)}
    ):
        raise ValueError("Unexpected shards or corrupt aggregate")
    chunk_by_index = {c["key"]["index"]: c for c in chunks}
    records = []
    for t in data["trials"]:
        index = next(
            i for i, trial in enumerate(data["trials"]) if trial["id"] == t["id"]
        )
        chunk = chunk_by_index.get(index)
        if chunk is not None:
            records.append(row(t["params"], chunk["result"]))
    print(
        "verified",
        len(records),
        "worker trial seconds",
        sum(c["seconds"] for c in chunks),
    )
    if routes is not None:
        result = artifact(data, records, Routes(**json.loads(routes.read_text())))
        write(root / "transport.json", result)
        print("transport SHA256", identity(result))
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("op", choices=("prepare", "bind", "merge", "combine"))
    parser.add_argument(
        "mode", choices=("repair", "pilot", "principal", "first10", "next10")
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--image", default="")
    parser.add_argument("--routes", type=Path)
    args = parser.parse_args()
    if args.op == "prepare":
        args.root.mkdir(parents=True)
        plan = candidate(args.mode)
        write(args.root / "candidate.json", plan)
        print(args.mode, len(plan["trials"]), plan["bank_id"], identity(plan))
    elif args.op == "combine":
        if args.mode != "principal" or args.routes is None:
            parser.error("combine requires principal and approved --routes")
        records = [
            r
            for stage in ("first10", "next10")
            for r in merge(args.root / stage, stage, args.image, None)
        ]
        result = artifact(
            dict(candidate("principal"), image=args.image),
            records,
            Routes(**json.loads(args.routes.read_text())),
        )
        write(args.root / "transport.json", result)
        print("transport SHA256", identity(result))
    elif args.op == "bind":
        bind(args.root, args.mode, args.image)
    else:
        merge(args.root, args.mode, args.image, args.routes)
