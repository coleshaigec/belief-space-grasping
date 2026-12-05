import csv
import logging
import os
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

from numpy.random import SeedSequence, default_rng

from adaptive_grasping.app import Application
from adaptive_grasping.config import RunConfig

TRIAL_FIELDS = ("trial_id", "trial_seed", "steps", "simulation_seconds")


def sync_record(stream: TextIO) -> None:
    stream.flush()
    os.fsync(stream.fileno())


def run_fixture(
    app: Application,
    config: RunConfig,
    destination: Path,
    log: logging.Logger,
    check_interrupted: Callable[[], None],
) -> None:
    with (destination / "trials.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(TRIAL_FIELDS)
        sync_record(stream)
        for trial in range(config.trials):
            check_interrupted()
            # Namespace zero is reserved for fixture trials. Derive each seed by ID.
            sequence = SeedSequence(config.seed, spawn_key=(0, trial))
            seed = int(default_rng(sequence).bit_generator.random_raw())
            if config.video is None:
                app.run(config.steps, check_interrupted=check_interrupted)
            else:
                from adaptive_grasping.video import record

                record(app, config, destination, check_interrupted)
            writer.writerow((trial, seed, config.steps, app.simulator.data.time))
            sync_record(stream)
            log.info("Completed trial %s/%s", trial + 1, config.trials)
