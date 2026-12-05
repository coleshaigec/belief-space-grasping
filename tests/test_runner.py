import csv
import json
import signal
from pathlib import Path

import pytest

from adaptive_grasping import bootstrap
from adaptive_grasping.config import load_config

MODEL = Path("models/common/world.xml").resolve()


def fixture_config(tmp_path: Path) -> Path:
    path = tmp_path / "smoke.json"
    path.write_text(
        json.dumps(
            {
                "experiment": "smoke",
                "model": str(MODEL),
                "steps": 5,
                "trials": 2,
                "seed": 505,
            }
        )
    )
    return path


def test_config_rejects_unknown_fields(tmp_path: Path) -> None:
    path = fixture_config(tmp_path)
    data = json.loads(path.read_text())
    data["unexpected"] = True
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="unexpected"):
        load_config(path)


def test_fixture_artifacts_are_reproducible_and_distinct(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = fixture_config(tmp_path)
    output = tmp_path / "results"
    monkeypatch.setenv("EK505_GIT_REVISION", "test-revision")
    monkeypatch.setenv("EK505_GIT_DIRTY", "false")
    assert bootstrap.execute(config, output) == 0
    assert bootstrap.execute(config, output) == 0
    first, second = (output / "smoke").iterdir()
    assert (first / "trials.csv").read_bytes() == (second / "trials.csv").read_bytes()
    manifest = json.loads((first / "manifest.json").read_text())
    assert manifest["status"] == "completed"
    assert manifest["git_revision"] == "test-revision"
    assert manifest["git_dirty"] is False
    resolved = json.loads((first / "config.resolved.json").read_text())
    assert resolved["model"] == str(MODEL)
    assert resolved["video"] is None
    assert (first / "summary.csv").is_file()


def test_interruption_preserves_completed_trials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = fixture_config(tmp_path)
    output = tmp_path / "results"
    app = bootstrap.create_application(MODEL)

    class InterruptAfterFirstTrial:
        simulator = app.simulator

        def run(self, steps: int, **kwargs: object) -> None:
            app.run(steps)
            signal.raise_signal(signal.SIGTERM)

    monkeypatch.setattr(
        bootstrap, "create_application", lambda _: InterruptAfterFirstTrial()
    )
    assert bootstrap.execute(config, output) == 143
    (run,) = (output / "smoke").iterdir()
    with (run / "trials.csv").open(newline="") as stream:
        assert [row["trial_id"] for row in csv.DictReader(stream)] == ["0"]
    manifest = json.loads((run / "manifest.json").read_text())
    assert manifest["status"] == "interrupted"
    assert not (run / "summary.csv").exists()
