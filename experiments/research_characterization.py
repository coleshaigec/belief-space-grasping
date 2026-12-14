"""Run the existing physical evaluator locally or reconstruct approved archived transport."""

import os
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from itertools import product

from adaptive_grasping.characterization import Grid
from adaptive_grasping.delivery import Routes
from adaptive_grasping.economics import Outcome
from adaptive_grasping.scenarios import (
    BankSpec,
    Population,
    generate_bank,
    identity,
    write_json,
)
from adaptive_grasping.transport import Transport
from experiments.research_runs import (
    ROOT,
    execution,
    production_inputs,
    read,
    resolve_treatment,
    sha256,
)
from scc import build_characterization, transport17, verify_characterization

ROUTES = ROOT / "configs/approved-routes-wb18b.json"
SETUP = ROOT / "configs/transport17.json"
VOL = ROOT / "experiments/volumetric"
APPARATUS = ROOT / "configs/cartesian-synthetic.json"
CRADLE = ROOT / "configs/cradle-synthetic.json"


def verify(path, digest, config=None):
    data = read(path)
    domain = data["domain"]
    if data["source"] == "synthetic":
        raise ValueError("Research characterization requires physical terminal records")

    def bounds(value):
        if not isinstance(value, dict) or set(value) != {"low", "high"}:
            raise ValueError("Invalid stored population interval")
        return [value["low"], value["high"]]

    pop = Population.parse(
        {
            key: [bounds(item) for item in value]
            if key in ("position", "rotation_xyz")
            else bounds(value)
            for key, value in domain["population"].items()
        }
    )
    transport = Transport(
        data,
        Grid(**domain["grid"]),
        pop,
        source=data["source"],
        expected_digest=digest,
    )
    validate_counts(data)
    if config is not None:
        cfg = resolve_treatment(config, path)
        production_inputs(cfg)
    print(f"{data['schema']} {transport.digest}: {len(data['records'])} accepted")
    return data


def validate_counts(data):
    cells = {}
    routes = Routes(**data["routes"])
    for row in data["records"]:
        outcome = Outcome[row["outcome"]]
        if outcome is Outcome.DIVERT or row["duration"] != routes.seconds(
            outcome, row["simulated"], row["diagnostics"]["returned"]
        ):
            raise ValueError("Transport outcome or route duration mismatch")
        cells.setdefault(tuple(row["cell"]), Counter())[outcome.name] += 1
    seen = set()
    for row in data["counts"]:
        cell = tuple(row["cell"])
        if cell in seen or cell not in cells:
            raise ValueError("Duplicate or unexpected transport count cell")
        seen.add(cell)
        counts = cells[cell]
        total = counts.total()
        if row["N"] != total:
            raise ValueError("Transport completed count mismatch")
        if data["schema"] == "population-joint-v1-r1":
            for name in ("SUCCESS", "FAILED", "DROP"):
                if (
                    row[name] != counts[name]
                    or row["p_" + name.lower()] != counts[name] / total
                ):
                    raise ValueError(
                        "Transport outcome counts or probabilities mismatch"
                    )
        else:
            failures = counts["FAILED"] + counts["DROP"]
            if row["B"] != failures or row["p_fail"] != failures / total:
                raise ValueError("Transport failure count or probability mismatch")
    if seen != cells.keys():
        raise ValueError("Incomplete transport count cells")


def reconcile(out, raw, candidates, routes):
    with execution(
        out,
        "characterize",
        "paper-archive",
        raw_input=str(raw.resolve()),
        original_candidate_input=str(candidates.resolve()),
        routes_sha256=sha256(routes),
    ):
        data, digest = build_characterization.build(raw, candidates, routes, out)
        expected = read(ROOT / "configs/paper-profile.json")["transport_digest"]
        if digest != expected:
            raise ValueError(
                "Rebuilt transport differs from the approved paper artifact"
            )
        print(f"{len(data['records'])} accepted, digest {digest}")


def audit(out, transport, digest, counts, routes):
    verify(transport, digest)
    with execution(
        out,
        "verify-characterization",
        "paper-archive",
        transport_digest=digest,
        counts_sha256=sha256(counts),
        routes_sha256=sha256(routes),
    ):
        verify_characterization.verify(transport, counts, routes, out)


def trial(folder, params, routes):
    folder.mkdir()
    write_json(folder / "input.json", params)
    command = [
        sys.executable,
        "-c",
        (
            "import json, sys\n"
            "from pathlib import Path\n"
            "from transport17 import evaluate\n"
            "folder = Path(sys.argv[1])\n"
            "result = evaluate(json.loads((folder / 'input.json').read_text()))\n"
            "(folder / 'physical.json').write_text(json.dumps(result, allow_nan=False))\n"
        ),
        str(folder.resolve()),
    ]
    env = {**os.environ, "PYTHONPATH": str(VOL), "MUJOCO_GL": "disable"}
    with (folder / "evaluator.log").open("x") as log:
        completed = subprocess.run(
            command,
            check=False,
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    if completed.returncode:
        raise RuntimeError(
            f"Physical evaluator exit {completed.returncode}. See {folder / 'evaluator.log'}"
        )
    record = transport17.row(params, read(folder / "physical.json"))
    return dict(
        record,
        duration=routes.seconds(
            Outcome[record["outcome"]],
            record["simulated"],
            record["diagnostics"]["returned"],
        ),
    )


def physical(out, cells, seed, count, workers, routes_path):
    setup = read(SETUP)
    pop = Population.parse(setup["population"])
    approved = Grid(**setup["grid"])
    if workers < 1 or not cells:
        raise ValueError("Specify approved cells and a positive worker count")
    grid = Grid(*(tuple(sorted({cell[j] for cell in cells})) for j in range(3)))
    domain_cells = list(product(grid.stiffness, grid.friction, grid.force))
    if set(cells) != set(domain_cells) or len(cells) != len(domain_cells):
        raise ValueError(
            "Selected cells must form a complete, unique Cartesian subgrid"
        )
    if not set(cells).issubset(
        product(approved.stiffness, approved.friction, approved.force)
    ):
        raise ValueError("Selected cells are outside the approved physical grid")
    spec = BankSpec(pop, "characterization", seed, count)
    routes = Routes(**read(routes_path))
    effective = {
        "population": asdict(pop),
        "grid": asdict(grid),
        "opening": 0.06,
        "min_z": 0.05,
        "apparatus": read(APPARATUS)["platform"],
        "cradle": read(CRADLE),
        "mesh": "WB1.4 3x3x3 full, lumped generalized bonds",
        "dt": 0.00025,
        "protocol": "qualify.run P only, 85% bilateral admission, gamma=1 tau=.2 damping=.25",
        "outcome_definition": "delivery.classify v2",
        "work_definition": "integrated numerical jaw friction J",
    }
    print(
        f"Local physical calibration: {len(domain_cells) * count} trials, {workers} workers"
    )
    with execution(
        out,
        "characterize",
        "research-calibration",
        bank=spec.metadata,
        workers=workers,
        physical=effective,
        routes=asdict(routes),
    ):
        domain = dict(
            effective, implementation=read(out / "execution.json")["source_sha256"]
        )
        bank = generate_bank(spec, out / "scenario-bank.json")
        trials = [
            {"cell": list(cell), "scenario": asdict(scenario), "history": ""}
            for scenario in bank.scenarios
            for cell in domain_cells
        ]
        write_json(out / "trial-plan.json", trials)
        (out / "trials").mkdir()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = [
                pool.submit(trial, out / "trials" / str(index), params, routes)
                for index, params in enumerate(trials)
            ]
            records = [job.result() for job in jobs]
        failures = Counter(
            tuple(r["cell"]) for r in records if r["outcome"] != "SUCCESS"
        )
        data = {
            "domain": domain,
            "schema": "population-joint-v1",
            "source": "calibration",
            "complete": True,
            "synthetic": False,
            "namespace": "characterization",
            "bank_id": bank.bank_id,
            "seed": seed,
            "trial_ids": [s.scenario_id for s in bank.scenarios],
            "records": records,
            "routes": asdict(routes),
            "counts": [
                {
                    "cell": list(c),
                    "N": count,
                    "B": failures[c],
                    "p_fail": failures[c] / count,
                }
                for c in domain_cells
            ],
            "run_sha256": identity([domain, bank.bank_id, trials]),
        }
        pin = identity(data)
        Transport(data, grid, pop, source="calibration", expected_digest=pin)
        write_json(out / "transport.json", data)
        (out / "transport.sha256").write_text(pin + "\n")
