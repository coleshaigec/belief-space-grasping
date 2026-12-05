import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from adaptive_grasping.scientific_config import (
    CHARACTERIZATION_SMOKE,
    SCENARIO_SMOKE,
    CharacterizationConfig,
    ScenarioConfig,
    parse_scientific,
)


@dataclass(frozen=True)
class VideoConfig:
    fps: int = 25
    width: int = 640
    height: int = 360
    camera: str = "overview"


@dataclass(frozen=True)
class RunConfig:
    experiment: str
    model: Path
    steps: int
    trials: int
    seed: int
    video: VideoConfig | None


def _object(value: Any, required: set[str], optional: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TypeError("Expected a configuration object")
    missing = required - value.keys()
    unknown = value.keys() - required - optional
    if missing or unknown:
        raise ValueError(
            f"Missing fields {sorted(missing)}, unknown fields {sorted(unknown)}"
        )
    return value


def _integer(value: Any, name: str, minimum: int = 1) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def load_config(path: Path) -> RunConfig | ScenarioConfig | CharacterizationConfig:
    document = json.loads(path.read_text())
    if isinstance(document, dict) and document.get("experiment") in (
        SCENARIO_SMOKE,
        CHARACTERIZATION_SMOKE,
    ):
        return parse_scientific(document, path)
    data = _object(
        document,
        {"experiment", "model", "steps", "trials", "seed"},
        {"video"},
    )
    experiment = data["experiment"]
    if experiment != "smoke":
        raise ValueError("experiment must be 'smoke'")
    if not isinstance(data["model"], str) or not data["model"]:
        raise ValueError("model must be a nonempty path")
    model = (path.resolve().parent / data["model"]).resolve()
    if not model.is_file():
        raise ValueError(f"Model not found: {model}")

    trials = _integer(data["trials"], "trials")
    video = None
    if data.get("video") is not None:
        options = _object(data["video"], set(), {"fps", "width", "height", "camera"})
        fps = _integer(options.get("fps", 25), "video.fps")
        width = _integer(options.get("width", 640), "video.width", 2)
        height = _integer(options.get("height", 360), "video.height", 2)
        camera = options.get("camera", "overview")
        if width % 2 or height % 2:
            raise ValueError("video width and height must be even")
        if not isinstance(camera, str) or not camera:
            raise ValueError("video.camera must be a nonempty camera name")
        if trials != 1:
            raise ValueError("video export requires a single trial")
        video = VideoConfig(fps, width, height, camera)

    return RunConfig(
        experiment,
        model,
        _integer(data["steps"], "steps"),
        trials,
        _integer(data["seed"], "seed", 0),
        video,
    )
