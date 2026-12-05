import csv
import logging
import os
import platform
import signal
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from adaptive_grasping.config import RunConfig, load_config
from adaptive_grasping.scenarios import NAMESPACES, write_json

if TYPE_CHECKING:
    from adaptive_grasping.app import Application


def create_application(model_path: Path) -> "Application":
    from adaptive_grasping.app import Application
    from adaptive_grasping.simulation.mujoco_adapter import MuJoCoAdapter

    return Application(simulator=MuJoCoAdapter(model_path=model_path))


class InterruptedRun(Exception):
    def __init__(self, signum: int) -> None:
        super().__init__(signal.Signals(signum).name)
        self.signum = signum


@contextmanager
def _signals() -> Iterator[list[int]]:
    pending: list[int] = []

    def receive(signum: int, _frame: object) -> None:
        if not pending:
            pending.append(signum)

    handlers = {
        signum: signal.signal(signum, receive)
        for signum in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        yield pending
    finally:
        for signum, handler in handlers.items():
            signal.signal(signum, handler)


def execute(config_path: Path, output_root: Path) -> int:
    config = load_config(config_path)
    started = datetime.now(UTC)
    run_id = f"{started:%Y%m%dT%H%M%SZ}-{uuid4().hex}"
    destination = output_root / config.experiment / run_id
    destination.mkdir(parents=True, exist_ok=False)
    print(destination, flush=True)

    manifest = {
        "schema_version": 1,
        "run_id": run_id,
        "experiment": config.experiment,
        "status": "running",
        "started_at": started.isoformat(),
        "seed": config.seed,
        "seed_namespace": {"fixture": 0}
        if isinstance(config, RunConfig)
        else NAMESPACES,
        "git_revision": os.getenv("EK505_GIT_REVISION"),
        "git_dirty": {"true": True, "false": False}.get(
            os.getenv("EK505_GIT_DIRTY", "")
        ),
        "image_id": os.getenv("EK505_IMAGE_ID"),
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "dependencies": {
                name: version(name) for name in ("adaptive-grasping", "mujoco", "numpy")
            },
            "mujoco_gl": os.getenv("MUJOCO_GL"),
        },
    }
    if not isinstance(config, RunConfig):
        manifest["synthetic"] = True
    manifest_path = destination / "manifest.json"
    start_time = time.monotonic()
    with _signals() as pending, (destination / "run.log").open("x") as stream:
        log = logging.getLogger("adaptive_grasping.experiment")
        log.setLevel(logging.INFO)
        log.propagate = False
        handler = logging.StreamHandler(stream)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        write_json(manifest_path, manifest)
        log.addHandler(handler)

        def check_interrupted() -> None:
            if pending:
                raise InterruptedRun(pending[0])

        status = "failed"
        exit_code = 1
        try:
            resolved = asdict(config)
            if isinstance(config, RunConfig):
                from adaptive_grasping.run import run_fixture

                resolved["model"] = str(config.model)
                write_json(destination / "config.resolved.json", resolved)
                check_interrupted()
                app = create_application(config.model)
                log.info("Started %s", run_id)
                run_fixture(app, config, destination, log, check_interrupted)
                check_interrupted()
                temporary = destination / "summary.csv.tmp"
                with temporary.open("x", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(("completed_trials", "steps_per_trial"))
                    writer.writerow((config.trials, config.steps))
                check_interrupted()
                temporary.replace(destination / "summary.csv")
            else:
                from adaptive_grasping.scientific_smoke import run_scientific_smoke

                if resolved.get("scenario_bank") is not None:
                    resolved["scenario_bank"] = str(resolved["scenario_bank"])
                write_json(destination / "config.resolved.json", resolved)
                log.info("Started synthetic fixture %s", run_id)
                run_scientific_smoke(config, destination, manifest, check_interrupted)
                check_interrupted()
            status = "completed"
            exit_code = 0
        except InterruptedRun as error:
            status = "interrupted"
            exit_code = 128 + error.signum
            log.warning("Interrupted by %s", error)
        except Exception:
            log.exception("Run failed")
        finally:
            manifest.update(
                status=status,
                exit_code=exit_code,
                finished_at=datetime.now(UTC).isoformat(),
                duration_seconds=time.monotonic() - start_time,
            )
            try:
                write_json(manifest_path, manifest)
                log.info("Run %s", status)
            finally:
                log.removeHandler(handler)
    return exit_code
