# Build engineering and WP1 verification

## Build architecture

The Python 3.12 distribution is `adaptive-grasping`. Hatchling builds the wheel and the source distribution from the package under `src/adaptive_grasping`. The wheel exposes the `adaptive-grasping` command and supports `python -m adaptive_grasping`. Both resolve the default MJCF through package resources, so a wheel installation can run from any working directory. `--model` accepts an explicit MJCF path. The original `models/common/world.xml` checkout path is a symlink to the packaged XML, keeping historical configuration-relative paths valid. Checkout-based research workflows use the top-level `experiments/`, `analysis/`, `scc/` and `configs/` trees.

`pyproject.toml` declares MuJoCo, NumPy and SciPy as package runtime dependencies. The uv `research` group retains the previously installed CVXPY, Matplotlib, pandas and PyYAML versions for historical checkout workflows. The `dev` group carries Pytest, Ruff and Pyright. Native `uv sync --locked` installs both default groups. Docker runtime installation uses `--no-default-groups --no-editable`. The lockfile resolves and records hashes for the application and tool dependencies. Hatchling is separately pinned in the PEP 517 build requirements. Its isolated build requirements resolve through the package index.

## Native and container operation

Native development uses uv and Node.js on the executable search path for Pyright. Use `make setup`, then `make verify` and `make smoke` from the checkout. Pytest runs via `python -m pytest` so checkout-only imports such as `analysis` resolve. Ruff covers checkout code and excludes generated artifact directories. Pyright includes the package, tests, research and analysis scripts, SCC helpers, and manuscript entry point. Existing assertions and tolerances remain active.

Docker uses a digest-pinned Python Bookworm base and uv build tool, with a dated Debian package index for system packages. The shared base provides GLFW, OSMesa and FFmpeg. The `package` stage uses the same uv lockfile as native development. The `runtime` stage copies the installed virtual environment, the legacy explicit model paths, and the configuration directory. The `dev` stage includes the checkout code and tests, the locked development and research groups, Make, and Debian's Node.js. It sets `UV_NO_SYNC=1` after provisioning so `uv run` uses the existing environment during offline checks. Rebuild the dev image when changing dependencies. BuildKit needs network access on a cold build for registries, Debian snapshots and Python distributions. The smoke containers run with the network disabled. See [uv's Docker integration guide](https://docs.astral.sh/uv/guides/integration/docker/).

```sh
make build IMAGE=ek505:runtime
make smoke-container IMAGE=ek505:runtime STEPS=5
docker run --rm --network none --workdir /tmp ek505:runtime adaptive-grasping --steps 5

make build TARGET=dev IMAGE=ek505:dev
docker run --rm --network none ek505:dev make verify
```

Set `PLATFORM=linux/arm64` or `PLATFORM=linux/amd64` on the Docker Make commands to request a specific architecture. Omitting it uses Docker's default. The runtime runs as UID/GID 65532 and defaults to the packaged numerical smoke. Its image-local `/app/results` is writable by that user. The configured Make smoke targets explicitly bind the config directory read-only and a results directory writable, and use the invoking user's UID/GID for output ownership. Set `RESULTS` to a fresh path for verification runs. Use `CONFIGS` for an alternate directory whose relative model paths resolve in the image. Runtime defaults to `MUJOCO_GL=disable`. `make smoke-render` selects CPU rendering through `MUJOCO_GL=osmesa` before Python imports MuJoCo, then encodes MP4 with FFmpeg. See [MuJoCo's rendering documentation](https://mujoco.readthedocs.io/en/latest/programming/rendering.html).

| Target | Behavior |
| --- | --- |
| `help` | List targets, key overrides and compatibility aliases. |
| `setup` | Provision the locked development and research environment. `sync` is an alias. |
| `build` | Build `IMAGE` for the selected `PLATFORM` and Docker `TARGET`. |
| `format`, `format-check` | Apply Ruff formatting or verify it without edits. |
| `lint`, `typecheck` | Run Ruff and Pyright, respectively. |
| `test` | Run the source-checkout suite. Set `PYTEST_ARGS=` to include the seven archive-backed cases. |
| `lock-check`, `verify` | Check lock consistency. The aggregate also runs lint, format check, Pyright and tests. `check` is an alias for the aggregate. |
| `smoke`, `smoke-container` | Advance a fixture MJCF for `STEPS` steps with graphics disabled. `run` and `smoke-local` alias the native target. `docker-run` aliases the image target. |
| `experiment-smoke`, `smoke-render` | Persist a numerical fixture or an offscreen video fixture. |
| `scenario-smoke`, `characterization-smoke` | Exercise synthetic scenario generation and characterization data plumbing. |
| `clean` | Remove local Python tool caches. |

For archive-backed checks, restore the original transport artifact using the [submission reproduction guide](manuscript-submission.md#reproduce-the-experiments-or-audit-archived-evidence), then run `make check PYTEST_ARGS=` from the checkout. A missing or invalid artifact fails that explicit run. Keeping the asset out of the default test command makes the default executable from a fresh checkout or from the built development image.

## Initial audit

Baseline revision was `ea17801` with a clean Git working tree. The audit covered 627 tracked paths, including 440 configuration files, 62 experiment files, 19 test files and 45 documentation or evidence files. The checkout also contained approximately 2.4 GB under ignored `outputs/` and 264 KB under ignored `results/`.

| Severity | Finding and evidence |
| --- | --- |
| High | `make -k check` exited 2. Ruff reported 12 findings and one file requiring format changes, all in `experiments/wb112_diagnostics.py`. Pyright reported 22 errors, including 20 import errors from ignored archival scripts and two invalid function-attribute references in a tracked unused helper. Pytest's console entry point failed collection with `ModuleNotFoundError: No module named 'analysis'`. The module invocation passed 153 tests when the archive was available. |
| High | Seven integration tests depended on an ignored transport JSON at a checkout-relative path. Requiring this archive for the default gate blocked verification from a fresh checkout. |
| Medium | The src-layout Hatchling package installed, but the default CLI resolved an external relative MJCF path from the process working directory. The dependency list also installed plotting and historical research tools into the runtime. |
| Medium | The existing single-stage Docker build was already pinned, used a Debian snapshot, and ran a mount-free ARM64 smoke successfully. It defaulted Make to ARM64, bundled uv and build source in the execution image, and offered no development target. A Compose file was unnecessary for this single container. |
| Medium | The checked-in MuJoCo lock listed CPython 3.12 wheels for Linux aarch64 and x86_64, with glibc floors below Bookworm's. Wheel availability alone left native rendering and execution unverified on AMD64 at baseline. |
| Medium | Research scripts and configs expect checkout-relative archive paths. Historical SCC wrappers require SGE, a SIF image and its digest, and fixed container paths such as `/app`, `/input` and `/output`. They are outside the local build path. |
| Low | There was no `.github/` workflow tree. The README correctly described archive-backed reproduction, while the default Make verification instructions led to the collection issue. Build outputs from manuscript regeneration also lacked an explicit ignore entry. |
| Low | The empty root `config.yaml` and `src/.gitkeep` are historical scaffolding. Manuscript scripts, evidence, feasibility notes and original treatment configs have provenance value. All of these paths were retained. |

The host's default uv cache was blocked by the managed sandbox on the first attempt. Baseline verification was retried with local cache access. The implementation was also exercised with a fresh writable cache.

## Decisions and review inventory

- `pyproject.toml` and `uv.lock` define runtime, research and tool dependencies while preserving every existing resolved version. The existing packaging backend and repository layout were sufficient. Checkout research scripts keep their module and path conventions.
- `src/adaptive_grasping/__init__.py`, `src/adaptive_grasping/__main__.py` and `src/adaptive_grasping/assets/world.xml` give the installed CLI a regular package and a bundled default asset. `models/common/world.xml` preserves the old path. A single source XML prevents divergence between checkout and wheel fixtures.
- `Dockerfile` uses a shared base and separate dev and runtime targets. This keeps runtime tooling minimal while sharing the same lock, Python base, headless libraries and application entry point. Compose would duplicate the image and invocation settings.
- `Makefile`, `.gitignore` and `.dockerignore` expose the required commands, preserve compatibility aliases, and keep caches, common local credentials, and generated results outside version control or the Docker context as applicable.
- `experiments/wb112_diagnostics.py` receives Ruff formatting, import cleanup, and removal of an unreferenced draft helper and unused local assignments. The draft referred to nonexistent function attributes. The live diagnostics path uses `damage_diagnostics`; its equations were retained.
- `tests/test_smoke.py` adds the installed-package regression. `tests/test_commission.py`, `tests/test_scc.py`, `tests/test_wb111.py` and `tests/test_wb112.py` identify the existing archive-dependent cases with a marker. Their inputs and assertions were retained.
- `README.md` updates development commands and links here. `docs/build-engineering.md` records the implementation and evidence. No research archive or academic scaffold files were removed.

The wheel resolves its own model resource, and the runtime image copies the installed environment into the same path on the same pinned base.

```python
with as_file(files("adaptive_grasping").joinpath("assets", "world.xml")) as model:
    create_application(model).run(steps)
```

```dockerfile
FROM base AS runtime
COPY --from=package /app/.venv /app/.venv
# The following image layers copy fixtures and create the results directory.
ENV PATH="/app/.venv/bin:$PATH"
USER 65532:65532
CMD ["adaptive-grasping"]
```

## Verification record

Execution was local on Apple Silicon macOS with Docker Desktop on an aarch64 Linux VM. Native tools were CPython 3.12.14, uv 0.12.10 and Node.js 22.0.0. Containers used CPython 3.12.16 and uv 0.9.0 for provisioning. The main quality tools resolved to Ruff 0.17.6, Pyright 1.1.414 and Pytest 9.2.0. Each runtime installed MuJoCo 3.17.0 from the lock. SCC submissions, scheduler identities and resource consumption were zero, none and 0 SU, respectively. Verification used bounded tests and fixtures. No full research campaign, remote changes, publication, commits, tags or pushes were performed.

### Baseline commands

| Command | Exit | Observed |
| --- | --- | --- |
| `make -k check` | 2 | Ruff lint 12 errors, one format change, Pyright 22 errors, one Pytest collection error. |
| `MUJOCO_GL=disable MPLBACKEND=Agg uv run --locked python -m pytest -q` | 0 | 153 passed, four MuJoCo warnings. |
| `make smoke-local STEPS=5` | 0 | Five numerical steps. |
| `make build IMAGE=ek505:wp1-baseline` | 0 | ARM64 baseline image built, with cached dependency layers. |
| `make smoke-container IMAGE=ek505:wp1-baseline STEPS=5` | 0 | Mount-free ARM64 fixture completed. |
| `make experiment-smoke PLATFORM=linux/arm64 IMAGE=ek505:wp1-baseline RESULTS=/tmp/ek505-wp1/results-baseline` | 0 | Created the baseline numerical trial CSV in a fresh location. |

### Provisioning, distribution and quality gates

A temporary source tree copied tracked paths and the intended WP1 additions. It started without a virtualenv, build outputs or research archives. With `UV_CACHE_DIR=/tmp/ek505-wp1/uv-clean`, the initial `make setup` created the environment and downloaded locked dependencies. The first clean test run exposed a seventh archive dependency in the SCC integration test. After marking it, the following checks passed.

| Command | Exit | Observed |
| --- | --- | --- |
| `make help && make setup && make format && make verify && make smoke STEPS=5` in the temporary source tree | 0 | Help listed the interfaces. Setup checked 46 installed packages. Format left 164 files unchanged, lint passed, Pyright reported zero errors, and Pytest reported 147 passed and seven deselected. The native smoke passed. |
| `make check PYTEST_ARGS=` in the research checkout | 0 | Lock, Ruff and Pyright passed. All 154 tests passed, including the seven archive-backed checks. |
| `uv build --no-sources --out-dir /tmp/ek505-wp1/dist` | 0 | Built the source distribution and wheel. Both contained the fixture XML. |
| `uv export --locked --no-default-groups --no-emit-project --output-file /tmp/ek505-wp1/runtime-requirements.txt` | 0 | Exported the hashed runtime environment. |
| `uv venv --python 3.12 /tmp/ek505-wp1/wheel-env` followed by `uv pip sync --python /tmp/ek505-wp1/wheel-env/bin/python --require-hashes /tmp/ek505-wp1/runtime-requirements.txt` | 0 | Created a separate runtime environment and installed the hashed dependencies. |
| `uv pip install --python /tmp/ek505-wp1/wheel-env/bin/python --no-deps /tmp/ek505-wp1/dist/adaptive_grasping-0.1.0-py3-none-any.whl` and `uv pip check --python /tmp/ek505-wp1/wheel-env/bin/python` | 0 | Wheel installed and package compatibility check passed. |
| `MUJOCO_GL=disable wheel-env/bin/adaptive-grasping --steps 5` and `MUJOCO_GL=disable wheel-env/bin/python -m adaptive_grasping --steps 5` from `/tmp/ek505-wp1` | 0 | Both installed entry points used the packaged fixture outside the source tree. |
| `git diff --check` and `git ls-files -ci --exclude-standard` | 0 | No whitespace errors or tracked files matching current ignore rules. The Git inventory contained only WP1 files. |

The four warnings in the native full suite and the baseline came from compiling a fruit flex object with no equality constraints or passive forces in `experiments/volumetric/hardening.py`, exercised by `test_compiled_guard` and `test_clearance`. They are pre-existing simulation observations. This work package made no change to that model.

### Container evidence

These commands were run for `arch=arm64` and `arch=amd64`. The build context came from the temporary source tree and excluded host Python packages and virtual environments. Runtime verification used locally built images without a source bind mount.

```sh
make build PLATFORM=linux/$arch IMAGE=ek505:wp1-$arch
make smoke-container PLATFORM=linux/$arch IMAGE=ek505:wp1-$arch STEPS=5
docker run --rm --pull never --platform linux/$arch --network none \
    --read-only --cap-drop ALL --workdir /tmp ek505:wp1-$arch \
    adaptive-grasping --steps 5
make experiment-smoke smoke-render scenario-smoke characterization-smoke \
    PLATFORM=linux/$arch IMAGE=ek505:wp1-$arch RESULTS=/tmp/ek505-wp1/results-$arch
```

Each command exited 0 on both architectures. Runtime image inspection reported Linux ARM64 and AMD64 as requested. The processes reported `aarch64` and `x86_64`, UID 65532 and an installed MuJoCo module under `/app/.venv`. A runtime import check confirmed that Pytest, Pyright, Matplotlib, pandas, CVXPY and PyYAML were absent. Native packages installed on both architectures, including Debian's GLFW, OSMesa and FFmpeg. The four configured fixture manifests per architecture reported `status=completed` and `exit_code=0`. Containerized FFprobe reported H.264, 640×360, 25 fps and 26 readable video frames on each architecture. Both rendering commands ran without GPU devices, host display forwarding or privileged mode. The mount-free numerical invocation also used a read-only filesystem and dropped all capabilities.

| Development-image command | Exit | Observed |
| --- | --- | --- |
| `make build PLATFORM=linux/arm64 TARGET=dev IMAGE=ek505:wp1-dev-arm64` | 0 | Built the ARM64 development image. |
| `docker run --rm --pull never --platform linux/arm64 --network none ek505:wp1-dev-arm64 make check smoke STEPS=5` | 0 | Lock, lint, formatting and Pyright passed. 147 passed, seven deselected and four warnings. The smoke completed. |
| `make build PLATFORM=linux/amd64 TARGET=dev IMAGE=ek505:wp1-dev-amd64` | 0 | Built the AMD64 development image. |
| `docker run --rm --pull never --platform linux/amd64 --network none ek505:wp1-dev-amd64 make check smoke STEPS=5` | 2 | Lock, lint, formatting and Pyright passed. Pytest reported 146 passed, one Cartesian tracking failure, seven deselected and four warnings. Make stopped before the smoke target. |
| `docker run --rm --pull never --platform linux/amd64 --network none ek505:wp1-dev-amd64 make smoke STEPS=5` | 0 | The standalone development-image numerical smoke completed. |

During development-image verification, the first offline invocation attempted to rebuild the editable package, and a later test run exposed a missing Dockerfile in the image's source fingerprint inputs. The final dev stage uses its preinstalled environment offline and copies the Dockerfile for those tests.

Temporary verification files are under `/tmp/ek505-wp1`. The configured fixture outputs are distinct from the original research archives. The local build tags are for inspection only.

### Platform matrix

| Platform | Status | Evidence and limits |
| --- | --- | --- |
| macOS ARM64 | Verified for native numerical execution | Clean install, distribution build, wheel CLI, static gates, smoke and full archive-backed test suite. Native rendering and GUI were unverified. |
| Linux ARM64 | Verified on Docker Desktop's ARM64 VM | Runtime and dev builds, mount-free numerical fixture, OSMesa video, synthetic fixtures and passing offline development gate. |
| Linux AMD64 | Runtime fixtures verified under Docker Desktop emulation | Runtime and dev builds, x86_64 guest process, mount-free fixture, OSMesa video and synthetic fixtures. The development suite has one Cartesian tracking failure. |
| Linux AMD64 on physical hardware | Inferred for the same Bookworm image and wheels | No native x86_64 host or performance measurement was available. |
| Other operating systems, EGL and interactive GLFW | Unverified | WP1 exercised numerical execution and CPU offscreen rendering. |

### New and modified test cases

The original archive is `outputs/wb18b/characterization/transport.json`. The seven marker-only cases use that same input and continue to make their original assertions. All seven passed in the 154-test native run.

| Test | Exact input and fixture | Expected result and basis | Observed |
| --- | --- | --- | --- |
| `test_smoke.py::test_default_cli_model_outside_checkout` | Launches the current virtualenv's Python via `-m adaptive_grasping --steps 5` with an empty Pytest temporary working directory and a 30-second timeout. | Exit 0 because the default model is a package resource and the numerical smoke needs neither a local MJCF path nor a renderer. | Passed in native verification. A separately installed wheel also passed both CLI forms outside the source tree. |
| `test_commission.py::test_real_pairing_and_joint_values` | `configs/wb19b-costly.json`, four calibration and 12 evaluation workpieces and the archive, using a temporary output directory. | Policies share workpiece identities and truth. Histories, drop accounting and fixed-probe timing satisfy their configured contracts. Direct averaging of archived rows matches the terminal model within `1e-12`. | Passed. |
| `test_commission.py::test_bank_portability` | `configs/wb19b-short.json` with characterization-bank x-coordinate perturbations of `1e-18` and `1e-7`. | Accept floating-point roundoff and reject the larger mismatch, preserving bank identity checks. | Passed. |
| `test_scc.py::test_production_runner_real_artifact_engineering_end_to_end` | `configs/production-verification-wb19av.json`, four calibration and four evaluation workpieces and a temporary output directory. | Match the frozen logical artifact digest and schema. Three policies each report four workpieces, with consistent probe totals and solver residuals within `1e-12`. | Passed. |
| `test_wb111.py::test_action_domain` | `wb111_design.config("test")` derived from `configs/wb110/nominal.json`, zero cost, both grasp-required settings, 16 intervals, two calibration and four evaluation workpieces. | In each policy family, restriction selects the highest-valued grasp. The unrestricted zero-cost fixture prefers diversion. | Passed. |
| `test_wb111.py::test_selection` | Three explicit mock candidates plus the same bounded WB1.11 design and archive. | Selection prefers calibration value over evaluation value. Calibration enumerates 21 distinct sequences and evaluated histories follow the selected probe order and forces. | Passed. |
| `test_wb111.py::test_time_and_commercial_isolation` | WB1.11 settings `(noncontact, tier scale) = (0,1), (1.5,1), (0,0.25)`, 16 intervals, two calibration and four evaluation workpieces. Also uses the existing two-state analytical fixture with a 0.5-second probe. | Rate matches `0.8 / (3 + noncontact)`. Paired exposure, damage, observations and outcomes match across the variants. Noncontact time adds 1.5 seconds to the realized duration. | Passed. |
| `test_wb112.py::test_rate_fee` | `configs/wb111/A3.json`, 12 intervals, one calibration and two evaluation workpieces, comparing the existing fee with a 0.5 drop fee. | Expected reward decreases by 0.5 times each action-cell drop frequency. Fixed and adaptive rates agree with the independent terminal-vector calculation within `1e-12`. | Passed. |

### Scientific preservation and remaining work

The baseline ARM64 numerical trial CSV matched both new runtime CSVs byte for byte. Each used `configs/smoke.json`, master seed 505, three trials and 500 steps per trial. The resulting trial seeds were `7612094569823255494`, `6561863080712855472` and `10250795903926445635`. Each row reported `1.0000000000000007` simulated seconds. The MJCF bytes matched the baseline Git object with SHA-256 `f6b15d8228b9f453a4fe92fb4902e783f5dd09dcb6b566bac3f969df719fec2f`. The archived transport file retained SHA-256 `a737ecfa6412c1f1017f22b6c69e0d3bb800ac17170f98b7b1d0d677c83eb224`. An AST comparison of the diagnostics script matched all seven live functions after excluding the three removed unused assignments. All 46 third-party lock entries, including artifact hashes, matched the baseline.

The implementation changes touch no policy, plant, estimator, treatment configuration, randomization logic or experimental output. The fixture checks and deterministic tests verify software behavior. New empirical validation and production characterization were outside this work package. The historical SCC source fingerprint includes the Dockerfile, lock and package Python files, so future candidates receive a different build fingerprint. Historical research records continue to identify their original source and image.

#### Existing Cartesian instability under AMD64 emulation

`test_cartesian.py::test_t5_t6_tracking_and_isolation` passed on native macOS ARM64 and in the Linux ARM64 development image. Under AMD64 emulation, the first specimen passed the tracking bounds. The second specimen triggered MuJoCo's QPOS instability warning at DOF 6 and simulated time 0.0300 seconds. The unchanged Cartesian guard raised `RuntimeError`. The isolated WP1 reproduction exited 2 through Make. The baseline reproduction used the same AMD64 development image and dependency versions with source and tests from `git archive ea17801`. It exited 1 through Pytest and printed the same six tracking peaks, the same warning and the same simulated time. The model, tolerances and failing assertion remain in place. Whether this instability reproduces on physical AMD64 hardware is unverified.

```sh
docker run --rm --pull never --platform linux/amd64 --network none \
    ek505:wp1-dev-amd64 make test \
    PYTEST_ARGS='-q -s tests/test_cartesian.py::test_t5_t6_tracking_and_isolation'

# Extract git archive ea17801 to /tmp/ek505-wp1/baseline-checkout first.
docker run --rm --pull never --platform linux/amd64 --network none \
    --mount type=bind,source=/tmp/ek505-wp1/baseline-checkout,target=/baseline,readonly \
    --mount type=bind,source=/tmp/ek505-wp1/baseline-checkout/src,target=/app/src,readonly \
    --workdir /baseline -e PYTHONPATH=/baseline/src ek505:wp1-dev-amd64 \
    /app/.venv/bin/python -c 'import inspect, pytest; from adaptive_grasping.simulation.cartesian import Cartesian; print(inspect.getfile(Cartesian), flush=True); assert inspect.getfile(Cartesian).startswith("/baseline/src/"); raise SystemExit(pytest.main(["-p", "no:cacheprovider", "-q", "-s", "tests/test_cartesian.py::test_t5_t6_tracking_and_isolation"]))'
```

Cold builds need registry, Debian snapshot and PyPI availability. Isolated build-backend transitive dependencies are resolved separately from the application lock. Native interactive viewing, EGL and physical AMD64 hardware remain unverified. Publishing, versioning, licensing and comprehensive public documentation remain later release work.

## WP2 handoff

- Run economic calibration and evaluation from the checkout through `uv run --locked python -m experiments.production_experiment <treatment.json> <new-output-dir>`. `configs/production-experiment-template.json` describes the production configuration shape. Configs declare a transport path and scenario settings, including separate calibration and evaluation seeds and counts. The runner checks the archived artifact and writes configuration and policy results. The small `configs/production-verification-wb19av.json` already exercises this path.
- Characterization has existing drivers in `scc/build_characterization.py`, `scc/reconcile_characterization.py`, `scc/verify_characterization.py` and `scc/transport17.py`. Their inputs include trial banks, configuration identities and archived characterization records. The SGE and Singularity launch scripts document historical execution. Any future SCC workload requires explicit workload-specific approval.
- The installed CLI's `--config` path supports fixture runs and synthetic scenario and characterization checks. The production runner remains a checkout entry point. The dev image stages the checkout code for verification. WP2 can build on these entry points and the existing artifact and provenance checks.
- The manuscript submission guide and feasibility notes retain the original campaign procedures and artifact references. CI workflows, GHCR publishing and release changes belong to later work packages.

## Git working tree

The review inventory above accounts for 18 paths. Fourteen tracked files are modified, the legacy model path changes from a regular file to a symlink, and three files are added. The index is empty of staged changes. The original archive and the temporary verification outputs remain outside the tracked tree.
