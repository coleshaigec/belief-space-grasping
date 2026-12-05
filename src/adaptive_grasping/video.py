# pyright: reportAttributeAccessIssue=false

import subprocess
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

import mujoco

from adaptive_grasping.app import Application
from adaptive_grasping.config import RunConfig


def record(
    app: Application,
    config: RunConfig,
    destination: Path,
    check_interrupted: Callable[[], None],
) -> None:
    options = config.video
    assert options is not None
    model = app.simulator.model
    data = app.simulator.data
    if options.fps * model.opt.timestep > 1:
        raise ValueError("video frame rate exceeds the simulation step rate")
    if mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_CAMERA, options.camera) < 0:
        raise ValueError(f"Unknown camera: {options.camera}")

    temporary = destination / "video.partial.mp4"
    command = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-filter_threads",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{options.width}x{options.height}",
        "-r",
        str(options.fps),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-threads",
        "1",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(temporary),
    ]
    try:
        with (
            mujoco.Renderer(
                model, height=options.height, width=options.width
            ) as renderer,
            (destination / "run.log").open("ab") as encoder_log,
        ):
            process = subprocess.Popen(
                command, stdin=subprocess.PIPE, stderr=encoder_log
            )
            try:
                pipe = process.stdin
                assert pipe is not None
                frame = 0

                def capture() -> None:
                    nonlocal frame
                    check_interrupted()
                    if float(data.time) + 1e-10 >= frame / options.fps:
                        renderer.update_scene(data, camera=options.camera)
                        pipe.write(renderer.render().tobytes())
                        frame += 1

                app.run(
                    config.steps, on_state=capture, check_interrupted=check_interrupted
                )
                pipe.close()
                deadline = time.monotonic() + 30
                while process.poll() is None:
                    check_interrupted()
                    if time.monotonic() >= deadline:
                        raise RuntimeError(
                            "Video encoder did not finish within 30 seconds"
                        )
                    with suppress(subprocess.TimeoutExpired):
                        process.wait(timeout=0.25)
                if process.returncode:
                    raise RuntimeError("Video encoder failed. See run.log.")
                check_interrupted()
            except BaseException:
                if process.poll() is None:
                    process.kill()
                process.wait()
                if process.stdin is not None:
                    with suppress(BrokenPipeError):
                        process.stdin.close()
                raise
        temporary.replace(destination / "video.mp4")
    finally:
        temporary.unlink(missing_ok=True)
