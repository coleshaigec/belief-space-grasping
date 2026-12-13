# EK505 adaptive fruit grasping

Linux ARM64 in Docker is the reference runtime. The original smoke experiments verify infrastructure using a static MuJoCo table and, for video, a separate scene that adds a falling marker to that same table. The fixture has no research workpiece, control policy, or characterization model.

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

## Phase 2 mechanics and synthetic characterization

```sh
make check
make build
make scenario-smoke
make characterization-smoke
```

The Phase 2 smoke configs contain **synthetic fixture values**. They are neither calibrated population distributions nor estimates of tomato handling reliability. Both targets run without MuJoCo or rendering. The characterization smoke uses deterministic hash parity to exercise binary outcome plumbing. Its default config persists a characterization bank before loading and evaluating it. To reuse an existing bank instead, replace `population`, `namespace`, and `count` in the characterization config with `scenario_bank`, a path relative to the config or an absolute in-container path, and use the bank's seed. The bank must use the `characterization` namespace. For the Make targets, prior runs are visible under `/app/results`.

### Constitutive model

`adaptive_grasping.mechanics.KelvinSLS` takes specimen stiffness, an unloaded reference diameter along the compression direction, and the constitutive parameters in SI units. Supply the reference diameter at the call site when mechanism geometry is available. `at_compression` holds a nominal whole-workpiece compression and reports force per finger. It handles delayed recontact after separation. `at_force` holds a positive per-finger force. `recover` propagates free shortening without assuming a jaw closure coordinate. Carry the returned state into the next interval to preserve creep memory and cumulative damage.

The delayed state uses closed-form updates. Compression holds use exact active-contact exposure, including a recontact time if needed. Positive force holds with evolving strain use adaptive quadrature, followed by the exact exponential damage update. `make check` runs the analytical mechanics verification. The model has no MuJoCo contact coupling. See the [WB1.2 constitutive extension](docs/specifications/constitutive-mechanics.md) for the frictional-work law, checkpoint semantics and configuration versioning.

### Scenario bank schema 1

`scenario-bank.json` contains a bank ID, population configuration and its ID, generator and NumPy versions, namespace and seed metadata, a synthetic-fixture marker, and ordered scenario records. Each record has an ID, ellipsoid semiaxes and mass, position, and a unit quaternion in `wxyz` order. The fixture configs accept a scalar for a fixed value or `[low, high]` for a uniform draw. Positions use metres. Rotation inputs use radians about the fixed X, Y, and Z axes in that order. Workstation-specific pose admissibility remains to be defined.

Mass comes from sampled effective density times ellipsoid volume. The optional inertia calculation uses the homogeneous ellipsoid approximation. PCG64 streams are indexed by namespace and scenario index. Characterization and evaluation use different namespace keys even with the same root seed. Every mechanical grid cell uses the same designated characterization bank. Stiffness and friction come directly from the grid.

### Characterization schema 2

| File | Contents |
|---|---|
| `characterization.json` | Status, schema, ledger and tensor checksums, manifest identity, software and simulator provenance, and hashed compatibility metadata covering grid, bank ID, scenario count, physical config, protocol, outcome definition, evaluator, and synthetic status. |
| `evidence-bank.json` | Self-contained copy of the scenario bank, including when a persisted external bank was used. |
| `counts.npz` | Float64 axes `stiffness`, `friction`, and `force`. Tensors `completed_trials` and `failures` are int64. The float64 `probabilities` tensor contains failures divided by completed trials in stiffness × friction × force order. Empty cells in incomplete artifacts use NaN. |
| `trials.csv` | Grid indices `i,j,l`, scenario ID, and completed binary outcome. |
| `lookup-smoke.json` | A successful exact-grid lookup, explicitly marked synthetic. |

A simulator or infrastructure exception aborts characterization, preserves completed outcomes, and publishes incomplete counts when storage remains available. If the process is forcibly killed, a `running` artifact also remains unavailable. The loader checks completion, caller-supplied compatibility, ledger and tensor checksums, bank and manifest integrity, unique exhaustive trial keys, and consistency among ledger, counts and probabilities. Legacy schema 1 characterizations are rejected. Preserve old evidence separately and regenerate to a fresh directory. Synthetic artifacts require explicit opt-in and are only intended for verification. Economic inputs belong outside the physical compatibility key. Use `probability` directly for expected-value computations or `draw` with a caller-supplied generator for explicit Bernoulli sampling. Final policy evaluation still requires independent physical trials.

### Force-hold integration cost

The current implementation uses adaptive quadrature for each force hold with evolving strain and active damage. For a positive integer exponent `p`, an exact alternative follows from expanding `(A + B exp(-t/τ))^p`. The constant term integrates to `A^p T`. Each exponential term with index `j > 0` contributes `binom(p,j) A^(p-j) B^j (τ/j) (1 - exp(-j T/τ))`. Divide the sum by `(d₀ ε_ref)^p` for exposure. This alternative is unimplemented.

For future belief propagation, writing `u = kx` gives `τ du/dt = γ Fₙ - u` and `δ = (Fₙ + u)/k`. Under a common force history, shared constitutive parameters, and shared initial `u`, the deformation evolution can be computed once. Force-controlled exposure scales with `k^(-p)` for a common reference diameter, with a separate diameter factor when it varies. This factorization pertains to positive prescribed-force segments. The current API and quadrature are unchanged.


## Cartesian engineering fixture

See [Cartesian platform and artifact verification](docs/cartesian-platform.md) for the approved spatial curve, provisional timing, geometry, command API and telemetry. The scene is generated from a supplied scenario. It is independent of the synthetic characterization evaluator.

From a clean output location, run the numerical fixture locally or render it with the reference image. The destination subdirectory must be new.

```sh
MUJOCO_GL=disable uv run --locked python experiments/cartesian_fixture.py outputs/cartesian-numerical
make build IMAGE=ek505:wb11
mkdir -p outputs
docker run --rm --network none --platform linux/arm64 -e MUJOCO_GL=osmesa \
  -v "$PWD/experiments:/experiments:ro" -v "$PWD/outputs:/out" \
  ek505:wb11 python /experiments/cartesian_fixture.py /out/cartesian-render --render
```

The video shows unloaded motion. The approved standalone constitutive equations remain separate from this engineering scene.


## WB1.2 volumetric feasibility

See the [research decisions and measured limitations](docs/feasibility/wb1.2.md). The scripts in experiments/volumetric are independent diagnostics. No flex material or feedback design has been selected for production. They require the project runtime and a new writable output directory. From the repository root, in Linux ARM64 with the project installed, run the following commands. Use a fresh path per campaign.

```sh
mkdir -p outputs/wb12
MUJOCO_GL=disable python experiments/volumetric/audit.py outputs/wb12/audit
MUJOCO_GL=disable python experiments/volumetric/batch.py outputs/wb12/trials
MUJOCO_GL=disable python experiments/volumetric/report.py outputs/wb12
MUJOCO_GL=disable python experiments/volumetric/plots.py outputs/wb12
MUJOCO_GL=disable python experiments/volumetric/tails.py outputs/wb12
MUJOCO_GL=disable python experiments/volumetric/tails.py outputs/wb12 --wide
MUJOCO_GL=osmesa python experiments/volumetric/render.py outputs/wb12/render
```

The last command requires OSMesa and FFmpeg and checks the rendered trace against the saved numerical run. These outputs are unsuitable for the characterization loader.

## WB1.3 review

See [incoming quality and conditional grading](docs/specifications/incoming-quality.md)
and [physical feasibility and limitations](docs/feasibility/wb1.3.md).
Run `uv run --locked pytest -vs tests/test_incoming.py` for the synthetic population.
From the project root, run `uv run --locked python experiments/volumetric/hardening.py outputs/new-plant`
or `uv run --locked python experiments/volumetric/memory.py outputs/new-memory`
with an existing parent and unused output names. The second program supplies
internal forces in Python. Its XML alone is mechanically incomplete.

## WB1.4 review

See [bounded network qualification](docs/feasibility/wb1.4.md) and
[simulator-independent renewal accounting](docs/specifications/economic-accounting.md).
Run `uv run --locked pytest -vs tests/test_bonds.py tests/test_economics.py`
for deterministic checks. The experimental plant requires Python bond forces.
Its MJCF alone cannot reproduce a trial. No production qualification is implied.

## WB1.5b local economic and information verification

See the [decision register and information model](docs/specifications/information.md),
[corrected economic accounting](docs/specifications/economic-accounting.md) and
[synthetic verification](docs/feasibility/wb1.5b.md). Run from the repository root.

```sh
uv run --locked python experiments/verify_information.py
uv run --locked pytest -vs tests/test_information.py tests/test_economics.py tests/test_incoming.py
uv run --locked python experiments/information_benchmark.py
make check
```

These local checks need no cluster access. The benchmark covers synthetic components only.

## WB1.6a local synthetic plant

See [physical diagnostics and conditioning](docs/feasibility/wb1.6a.md) and the
[processed sensor and regenerative plant specification](docs/specifications/reduced-plant.md).
Run `uv run --locked python experiments/reduced16.py --benchmark` for the
MuJoCo-blocked synthetic cycle and `uv run --locked pytest -vs tests/test_reduced.py tests/test_cradle.py`
for focused checks. The simulator-independent example uses predetermined actions.

### WB1.6b local controller

See the [decision register and algorithm](docs/specifications/controller.md) and [physical and numerical verification](docs/feasibility/wb1.6b.md).
From the repository root, run `uv run --locked python experiments/policy16.py` for the synthetic paired comparison with simulator imports blocked. Supply a fresh existing output directory as the first argument to save records and include benchmarks. This script writes fixed filenames.

[WB1.7a population and physical qualification](docs/feasibility/wb1.7a.md) supersedes the principal fixed geometry restriction and records probe timing and remaining contact limitations.

[WB1.7b qualification](docs/feasibility/wb1.7b.md) and [candidate SCC procedure](docs/wb17b-launch.md) describe the physical evaluator. No deployment or batch launch is authorized by these files.
