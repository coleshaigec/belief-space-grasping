# EK505 adaptive fruit grasping

Linux ARM64 in Docker is the reference runtime. The current experiments verify infrastructure using a static MuJoCo table and, for video, a separate scene that adds a falling marker to that same table. The fixture has no research workpiece, control policy, or characterization model.

## Reference workflow

From the repository root, with Docker and Git available:

```sh
make build
make smoke-container STEPS=5
make experiment-smoke
make smoke-render
```

The image pins the Python and uv base image digests and a Debian package snapshot. Python runtime dependencies resolve from `uv.lock`. The build needs access to the dependency registries. The smoke and experiment containers run without network access. `IMAGE` overrides the image tag and `PLATFORM` overrides the platform. Linux AMD64 is available as a build option but is outside the verified baseline.

The experiment targets mount `configs/` read-only and `results/` writable. They use the host user and group IDs for outputs. To use different host directories, pass absolute paths as `CONFIGS=/path/to/configs RESULTS=/path/to/results`. Model paths inside configs resolve relative to the config file in the container. The provided configs reference MJCF files baked into the image at `/app/models`. Rebuild the image after changing code or models. Make records the invocation checkout's Git revision and dirty state and the actual image ID, so a dirty checkout or an older image is visible in the provenance.

The entry point is `python -m adaptive_grasping`. Use `--model PATH --steps N` for a numerical smoke run or `--config PATH --output PATH` for a configured run. JSON configs select the current `smoke` fixture and specify the model, step count, trial count, and root seed.

Each configured run prints its output location in the container and creates a unique directory under `results/smoke/` on the host. The run saves:

- `manifest.json` with status, runtime information, image and Git provenance, root seed, and duration.
- `config.resolved.json` with effective settings and the resolved model path.
- `run.log` with trial progress and diagnostics.
- `trials.csv` with completed trial IDs, independently derived seeds, step counts, and simulated time. The fixture itself is deterministic and does not sample from these seeds.
- `summary.csv` after successful execution.
- `video.mp4` for rendering runs.

The CLI returns 0 on success, 2 for argument or configuration errors, and 1 for failures during a configured run. SIGINT and SIGTERM during an active run yield exit codes 130 and 143. Completed trial rows are flushed to disk as they finish. A graceful interruption is recorded in the manifest. A force-killed run can retain a `running` manifest or a temporary file. Treat such runs as incomplete and check the manifest before consuming final results.

## Offscreen video

`make smoke-render` selects `configs/render-smoke.json` and software rendering through OSMesa. It writes H.264 MP4 using the image's FFmpeg, with no display server. Configure the frame rate, even pixel dimensions within the scene's offscreen buffer, and named MJCF camera in the config's `video` object. Video export is single-trial. Frames sample actual simulated time without changing the physics timestep or sleeping to pace simulation. Numerical configs omit `video` and use `MUJOCO_GL=disable` in Docker.

## Local development

Use Python 3.12 and uv. Pyright also uses Node.js. Local macOS runs are for development.

```sh
make sync
make smoke-local STEPS=5
make check
```

`make check` runs Ruff lint and format verification, Pyright, and Pytest. `make format` applies formatting. The passive viewer remains available through `MuJoCoAdapter.view()` on an interactive host with MuJoCo's viewer prerequisites. Use the container target for reference video exports.
