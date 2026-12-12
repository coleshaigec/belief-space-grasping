# pyright: reportAttributeAccessIssue=false
"""Synthetic unloaded motion only. Run from the project root."""

import argparse
import json
import subprocess
from dataclasses import asdict
from pathlib import Path

import mujoco as mj
import numpy as np

from adaptive_grasping.scenarios import BankSpec, Population
from adaptive_grasping.simulation.cartesian import Cartesian, Platform, scene_xml
from adaptive_grasping.trajectory import Parabola, Quintic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()
    out: Path = args.output
    out.mkdir(parents=True, exist_ok=False)
    config = json.loads(Path("configs/cartesian-synthetic.json").read_text())
    c = Platform.parse(config["platform"])
    scenario = BankSpec(
        Population.parse(config["population"]), "evaluation", 505, 1, True
    ).sample(0)
    (out / "scenario.json").write_text(json.dumps(asdict(scenario), indent=2))
    (out / "scene.xml").write_text(scene_xml(c, scenario))
    robot = Cartesian(c, scenario)
    curve = Parabola(**config["path"])
    law = Quintic(config["duration"])
    steps = round(law.duration / c.dt)
    assert abs(steps * c.dt - law.duration) < 1e-12

    def execute(renderer=None):
        robot.reset()
        rows = []
        for i in range(steps + 1):
            t = law.duration * i / steps
            cmd = curve.timed(t, law)
            robot.command(*cmd.position, c.initial[2])
            row = robot.observe()
            row["command"] = cmd
            rows.append(row)
            if renderer is not None and i % 40 == 0:
                import matplotlib.pyplot as plt

                if i == 0:
                    renderer.update_scene(robot.data, camera="closeup")
                    plt.imsave(out / "closeup.png", renderer.render())
                renderer.update_scene(robot.data, camera="overview")
                plt.imsave(out / f"frame-{i // 40:03}.png", renderer.render())
            if i < steps:
                robot.step()
        return rows

    history = execute()
    (out / "history.jsonl").write_text(
        "".join(json.dumps(r, allow_nan=False) + "\n" for r in history)
    )
    import matplotlib.pyplot as plt

    actual = np.array([[row[k][:2] for k in ("q", "v", "a")] for row in history])
    command = np.array([row["command"] for row in history])
    time = np.array([r["time"] for r in history])
    delta = actual - command
    print("MuJoCo", mj.__version__, "steps", steps, "end time", time[-1])
    print("Peak absolute errors", abs(delta).max(axis=0))
    print("RMS errors", np.sqrt((delta**2).mean(axis=0)))
    print(
        "peak commanded",
        abs(command).max(axis=0),
        "peak observed",
        abs(actual).max(axis=0),
    )
    fig, axes = plt.subplots(3, 2, figsize=(10, 7), layout="constrained")
    for i, unit in enumerate(("m", "m/s", "m/s²")):
        for j, label in enumerate(("X", "Z")):
            ax = axes[i, j]
            ax.plot(time, command[:, i, j], color="#c95b25", lw=2, label="Command")
            ax.plot(time, actual[:, i, j], color="#126186", ls="--", label="Measured")
            ax.set_ylabel(f"{label} ({unit})")
            ax.grid(alpha=0.2)
            if i == 2:
                ax.set_xlabel("Time (s)")
    axes[0, 0].legend()
    fig.suptitle("Unloaded Cartesian motion • synthetic engineering fixture")
    fig.savefig(out / "tracking.png", dpi=150)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3), layout="constrained")
    axes[0].plot(*command[:, 0].T, label="Command")
    axes[0].plot(*actual[:, 0].T, "--", label="Measured")
    axes[0].set(xlabel="X (m)", ylabel="Z (m)", aspect="equal")
    axes[1].plot(time, 1000 * delta[:, 0, 0], label="X")
    axes[1].plot(time, 1000 * delta[:, 0, 1], label="Z")
    axes[1].set(xlabel="Time (s)", ylabel="Measured − command (mm)")
    for ax in axes:
        ax.legend()
    fig.savefig(out / "path.png", dpi=150)
    if args.render:
        with mj.Renderer(robot.model, height=540, width=960) as renderer:
            replay = execute(renderer)
        assert replay == history
        print("T8 rendered and unrendered telemetry identical", len(history))
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-framerate",
                "25",
                "-i",
                str(out / "frame-%03d.png"),
                "-pix_fmt",
                "yuv420p",
                "-threads",
                "1",
                "-c:v",
                "libx264",
                str(out / "unloaded.mp4"),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
