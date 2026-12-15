"""Local run lifecycle, treatment dispatch and paired numerical summaries."""

import csv
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager, redirect_stdout
from datetime import UTC, datetime
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path

from adaptive_grasping.scenarios import BankSpec, Population, identity, write_json
from experiments import production_experiment as production

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = "execution.json"
SCHEMA = "adept-research-run-v1"
LEDGER = "production-experiment.json"


def read(path):
    return json.loads(path.read_text())


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_fingerprint():
    files = [
        ROOT / name
        for name in ("pyproject.toml", "uv.lock", "Dockerfile", "main_results.py")
    ]
    for name in ("src", "experiments", "analysis", "scc", "configs"):
        files.extend(
            p
            for p in (ROOT / name).rglob("*")
            if p.is_file() and p.suffix in {".py", ".json", ".xml", ".sh", ".yaml"}
        )
    return identity({str(p.relative_to(ROOT)): sha256(p) for p in files})


def git_revision():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
        ).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return os.environ.get("EK505_GIT_REVISION") or None


def inventory(root):
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"Unexpected output entry: {path}")
        if path.is_file() and path != root / MANIFEST:
            files[str(path.relative_to(root))] = sha256(path)
        elif path.is_dir():
            files[str(path.relative_to(root)) + "/"] = "directory"
    return files


def timestamp():
    return datetime.now(UTC).isoformat()


@contextmanager
def execution(out, command, profile, **metadata):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=False, exist_ok=False)
    doc = {
        "schema": SCHEMA,
        "name": out.name,
        "command": command,
        "profile": profile,
        "status": "running",
        "started_at": timestamp(),
        "source_sha256": source_fingerprint(),
        "git_revision": git_revision(),
        "image_id": os.environ.get("EK505_IMAGE_ID"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "dependencies": {
            name: version(name)
            for name in (
                "adaptive-grasping",
                "numpy",
                "scipy",
                "mujoco",
                "pandas",
                "matplotlib",
            )
        },
        **metadata,
    }
    write_json(out / MANIFEST, doc)
    try:
        yield
        doc["status"] = "completed"
    except BaseException as error:
        doc["status"] = (
            "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        )
        doc["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        doc["finished_at"] = timestamp()
        doc["files"] = inventory(out)
        write_json(out / MANIFEST, doc)


def interrupt_on_term(_signum, _frame):
    raise KeyboardInterrupt("SIGTERM")


def checked_run(path, *, states=("completed",)):
    if path.is_symlink() or (path / MANIFEST).is_symlink():
        raise ValueError(f"Refusing linked run: {path}")
    doc = read(path / MANIFEST)
    if (
        doc.get("schema") != SCHEMA
        or doc.get("name") != path.name
        or doc.get("status") not in states
    ):
        raise ValueError(f"Expected a WP2 run in state {states}: {path}")
    if doc.get("files") != inventory(path):
        raise ValueError(f"Run output inventory failed verification: {path}")
    return doc


def cleanup(root, name):
    if not name or Path(name).name != name or name in {".", ".."}:
        raise ValueError("Select one run by directory name")
    root = root.absolute()
    if (
        any(part.is_symlink() for part in (root, *root.parents))
        or root.resolve() != root
    ):
        raise ValueError(
            "Use the canonical results root without symlinks or parent navigation"
        )
    path = root / name
    checked_run(path, states=("completed", "failed", "interrupted"))
    shutil.rmtree(path)


def config_path(name):
    path = Path(name)
    if path.is_file():
        return path
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"No treatment configuration: {name}")
    return ROOT / "configs" / (str(path) if path.suffix == ".json" else f"{path}.json")


def production_inputs(cfg):
    artifact = Path(cfg["transport_artifact"])
    production.build_inputs(cfg, artifact)
    return artifact


def resolve_treatment(path, transport=None, overrides=None):
    cfg = production.load_config(path)
    if transport is not None:
        cfg["transport_artifact"] = str(transport.resolve(strict=True))
    elif not Path(cfg["transport_artifact"]).is_absolute():
        cfg["transport_artifact"] = str((ROOT / cfg["transport_artifact"]).resolve())
    for key, value in (overrides or {}).items():
        bank, field = key.split("_", 1)
        if value is not None:
            cfg[bank][field] = value
    return cfg


def provenance(cfg):
    return {
        "config_digest": identity(cfg),
        "transport_digest": cfg["transport_digest"],
        "scenario_banks": {
            bank: BankSpec(
                Population.parse(cfg["population"]), bank, **cfg[bank]
            ).metadata
            for bank in ("calibration", "evaluation")
        },
    }


def run_treatment(out, path, cfg, profile):
    from experiments import wb111

    with execution(
        out,
        "experiment",
        profile,
        config_input=str(path),
        config_input_sha256=sha256(path),
        **provenance(cfg),
    ):
        target = out / "config.resolved.json"
        write_json(target, cfg)
        production.load_config(target)
        if cfg["policies"] == ["P0", "P1", "P2", "P3", "P4"]:
            wb111.run(cfg, out / "evaluation")
        else:
            with (out / "driver.log").open("x") as stream, redirect_stdout(stream):
                production.run(target, out / "evaluation")
        ledger = read(out / "evaluation" / LEDGER)
        validate_ledger(ledger, cfg)
        write_json(
            out / "calibration.json",
            {
                "scenario_bank": provenance(cfg)["scenario_banks"]["calibration"],
                "candidates": ledger.get("inventory", []),
                "policies": [
                    {
                        k: p[k]
                        for k in ("name", "rho", "rho_residual", "sequence")
                        if k in p
                    }
                    for p in ledger["policies"]
                ],
            },
        )


def validate_ledger(ledger, expected):
    cfg = ledger["config"]
    if dict(cfg, policies=expected["policies"]) != expected or not ledger["policies"]:
        raise ValueError("Ledger configuration or policy inventory mismatch")
    if "config_digest" in ledger and ledger["config_digest"] != identity(cfg):
        raise ValueError("Ledger configuration checksum mismatch")
    names = [p if isinstance(p, str) else p["name"] for p in expected["policies"]]
    if names != [p["name"] for p in ledger["policies"]]:
        raise ValueError(
            "Ledger policy names differ from the configured policy inventory"
        )
    pop = Population.parse(cfg["population"])
    cal = BankSpec(pop, "calibration", **cfg["calibration"])
    evaluation = BankSpec(pop, "evaluation", **cfg["evaluation"])
    ids = [evaluation.sample(j).scenario_id for j in range(evaluation.count)]
    if set(ids).intersection(cal.sample(j).scenario_id for j in range(cal.count)):
        raise ValueError("Calibration and evaluation overlap")
    pairing = None
    for policy in ledger["policies"]:
        rows = policy["per_workpiece"]
        if [r["scenario_id"] for r in rows] != ids:
            raise ValueError("Incomplete or out-of-order evaluation scenarios")
        current = [(r["audit_truth"], r["incoming_damage"]) for r in rows]
        if pairing is not None and current != pairing:
            raise ValueError("Evaluation policies do not share paired arrivals")
        pairing = current


def run_batch(out, rows, workers, profile):
    if workers < 1:
        raise ValueError("Workers must be positive")
    with (
        execution(out, "experiments", profile, treatments=list(rows), workers=workers),
        ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool,
    ):
        jobs = [
            pool.submit(run_treatment, out / name, path, cfg, profile)
            for name, (path, cfg) in rows.items()
        ]
        for job in jobs:
            job.result()


def research_batch(out, configs, transport, workers, execute):
    if workers < 1 or len({path.stem for path in configs}) != len(configs):
        raise ValueError("Provide a positive worker count and unique config filenames")
    rows = {path.stem: (path, resolve_treatment(path, transport)) for path in configs}
    for name, (_, cfg) in rows.items():
        print(name, cfg["calibration"]["count"], cfg["evaluation"]["count"])
    if execute:
        run_batch(out, rows, workers, "research")


def analyze(out, runs):
    from analysis.manuscript_data import calculate_paired_reward_rate_difference
    from experiments.wb111_analysis import weights

    summary, paired = [], []
    inputs = {}
    for run in runs:
        doc = checked_run(run)
        if doc["command"] == "experiments":
            inputs.update({run / tag: None for tag in doc["treatments"]})
        elif doc["command"] == "experiment":
            inputs[run] = None
        else:
            raise ValueError(f"Expected treatment outputs: {run}")
    for run in inputs:
        checked_run(run)
        ledger = read(run / "evaluation" / LEDGER)
        cfg = read(run / "config.resolved.json")
        validate_ledger(ledger, cfg)
        draw = weights(cfg["evaluation"]["count"])
        first = ledger["policies"][0]
        for policy in ledger["policies"]:
            records = policy["per_workpiece"]
            seconds = math.fsum(r["duration"] for r in records)
            summary.append(
                {
                    "run": str(run),
                    "policy": policy["name"],
                    "arrivals": len(records),
                    "reward": math.fsum(r["reward"] for r in records),
                    "seconds": seconds,
                    "rate": policy["reward_rate"],
                    "mean_probes": math.fsum(r["probe_count"] for r in records)
                    / len(records),
                    **{
                        k: sum(r["outcome"] == k for r in records)
                        for k in ("SUCCESS", "FAILED", "DROP", "DIVERT")
                    },
                }
            )
            if policy is not first:
                paired.append(
                    {
                        "run": str(run),
                        "policy": policy["name"],
                        "against": first["name"],
                        **calculate_paired_reward_rate_difference(
                            records, first["per_workpiece"], draw
                        ),
                    }
                )
    with execution(
        out,
        "analyze",
        "research",
        inputs={str(path): sha256(path / MANIFEST) for path in inputs},
    ):
        for name, rows in (("summary", summary), ("paired", paired)):
            fields = (
                list(rows[0])
                if rows
                else ["run", "policy", "against", "delta", "lo", "hi"]
            )
            with (out / f"{name}.csv").open("x", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
