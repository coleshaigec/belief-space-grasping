# Research orchestration and WP2 verification

## Audit at WP1 revision 4b4a9a7

The production runner `experiments.production_experiment` requires an externally pinned WB1.8b artifact and a non-synthetic configuration with distinct calibration and evaluation seeds. The final grasp-required study uses `experiments/wb111.py` instead. It solves all 21 fixed sequences and the adaptive policy on calibration scenarios, freezes P0–P4, then evaluates paired scenarios, reusing the selected fixed ledger for P3. The legacy WB1.10 unrestricted study has a separate runner and contributes only a historical plate and baseline context. The WB1.11 coarse design maps and earlier work blocks are exploratory except where their checked CSVs supply a submitted supplemental plate.

The final evidence aggregation reads 131 original ledgers, including 37 WB1.11 main treatments, 14 WB1.11 refinements, and 80 WB1.12 runs. Each archived ledger configuration matched its tracked JSON after removing the realized policy definitions. The raw ledger inventory totaled 428,847,214 bytes and the recorded treatment wall times summed to 19,603.88 seconds. Archived evidence additionally includes WB1.12 metrics and paired contrasts, stopping replay diagnostics, compact source CSVs, and the original WB1.10 and WB1.11 legacy plate tables.

```mermaid
flowchart TD
    P["Approved physical setup, ordered bank, image, seed 1718"] --> M["3,000 headless MuJoCo transport attempts"]
    M --> R["WB1.8a4 reconciliation and route accounting"]
    R --> T["Pinned WB1.8b transport (2,987 accepted, 13 excluded)"]
    C["Frozen treatments and distinct calibration and evaluation banks"] --> K["Calibrate fixed sequences and AdEPT"]
    T --> K
    K --> E["Evaluate P0–P4 on paired scenarios"]
    T --> E
    E --> L["Treatment ledgers and calibrated rates"]
    L --> A["Paired statistics and B1F25 stopping reconstruction"]
    L --> D["Archived evidence"]
    A --> S["Numerical sources and T1–T6"]
    D --> S
    H["Legacy WB1.10/WB1.11 supplemental CSVs"] --> F["Publication figures"]
    S --> F
    G["Geometry configs"] --> F
```

The historic SCC wrappers bind a launch bank to its image and evaluator hashes, write partition envelopes atomically, keep invalid runs separate, and check complete inventory at merge. They use SGE and Singularity with fixed mount paths. The paper transport consumer verifies the whole-document logical digest, population, grid, bank identity, scenario order, ledger disjointness, record coverage and counts through the existing schema. Draws retain outcome, both exposures and duration jointly. Economics does not enter the bank or mechanical identity. The historical images, launch banks and raw trajectories are upstream inputs only when reconstructing characterization. The compact transport file suffices for economic replay.

Before bounded execution, estimates were under 10 s for the small analytical demo, under 30 s for two bounded treatments, at most a few minutes for one MuJoCo trial, and under two minutes for CPU-only figure regeneration. Budget was two treatment worker processes, fewer than 1 GB process memory per job and a 1 GB scratch allowance for the bounded jobs and evidence exports. Original artifacts were available and reusable. The full 131-treatment campaign and 3,000 physical trials were excluded from WP2 execution.

## Profiles and execution interface

| Profile | Inputs and behavior |
| --- | --- |
| Demonstration | `demo` uses the existing WB1.6b synthetic 2×2×2 joint transport fixture and the real reduced mechanics, Gaussian likelihood, Bayesian update, finite-horizon stopping, calibration root solver and grasp selection. The public demo requires grasp commitment and compares immediate and adaptive controllers on the same arrivals. The synthetic rows and the resulting economic rates illustrate decisions under the supplied fixture. |
| Research | `experiment` runs an explicit production JSON or a named config under `configs/`. Legacy policy dictionaries select the existing production driver. The historical P0–P4 treatment config selects the WB1.11 driver. Explicit `--research-config` files allow concurrent independent treatments through `experiments`. `analyze --run` validates completed ledgers and reports rates and paired differences against the first configured policy. |
| Paper | `configs/paper-profile.json` freezes 131 treatment names, configurations, config bytes, original ledger checksums, transport identity and required figure, apparatus and analysis inputs. `experiments` plans this inventory by default. `--execute` runs the selected original workload. `analyze --archive-root` reconstructs the submitted numerical sources and tables from original ledgers and checked stopping diagnostics. `figures` reproduces the plotting stage from the original compact data. `reproduce` combines these paths when both archive inputs are supplied. |

| Make target | Operation and overrides |
| --- | --- |
| `help`, `verify`, `smoke` | Discovery and WP1 gates. `STEPS` controls the numerical smoke fixture. `make check PYTEST_ARGS=` also runs archive-backed tests. |
| `demo` | `OUT` sets the destination. `RESEARCH_ARGS` may set `--calibration-seed`, `--evaluation-seed`, `--calibration-count` and `--evaluation-count`. Defaults are 504, 505, 8 and 16. |
| `characterize` | Supply `RESEARCH_ARGS='--cell K MU FORCE ...'` for local physics or `--raw DIR --candidates DIR` to rebuild historical evidence. Repeated cells must form a unique Cartesian subgrid of the approved grid. `--seed` defaults to 1718 and `--count` defaults to one workpiece per cell. `--routes` is explicit optional metadata for route durations. |
| `verify-characterization` | Requires `TRANSPORT` and independent logical `DIGEST`. Optional `--config` checks production compatibility. `--counts CSV --output DIR` runs the original independent Bernoulli audit as well. |
| `experiment` | Set `TREATMENT` to e.g. `wb111/B1F25` or a JSON path. `TRANSPORT` overrides location only. Override scenario counts and seeds with the same CLI flags as the demo. Use an explicit JSON for other treatment parameters. |
| `experiments` | Plan all frozen treatments or pass repeatable `--treatment ID`. For a custom batch pass repeatable `--research-config FILE`. `WORKERS` controls processes for independent treatments and defaults to one. Pass `--execute` in `RESEARCH_ARGS` to run the printed workload. An individual treatment uses one process. |
| `analyze` | Pass one or more `--run DIR` values in `RESEARCH_ARGS` for completed treatments or batches, or set `ARCHIVE_ROOT` for the original manuscript analysis. An entire completed frozen campaign can be provided as `--campaign DIR` with the latter. |
| `figures` | Set `SOURCES` to the approved ZIP or its extracted `data/` directory. Optional repeated `--figure ID` selects figures from the commission registry. Omit for all 25 filesets. |
| `reproduce` | Same `SOURCES` input. Add `ARCHIVE_ROOT` to reconstruct tables and numeric sources before plotting. Optional `--campaign DIR` uses freshly executed, complete frozen ledgers and the original comparison/evidence inputs. |
| `clean-results` | Select an exact directory name with `RUN` and its canonical managed parent with `RESEARCH_ROOT`. Refuses a live or stale-running manifest, modified or extra inventory, ancestor links, linked runs, absolute run names and traversal. |
| `build` | `TARGET=research` selects the standalone research image. `TARGET=runtime` and `TARGET=dev` retain their WP1 behavior. `IMAGE` and `PLATFORM` retain their meanings. |

The default research root is `$(RESULTS)/research`. Most write targets default to a new child named for the target. Set `OUT` to a fresh path for each repeat. Make forwards `RESEARCH_ARGS` as shell arguments. In interactive or scripted use, `uv run --locked python -m experiments.research SUBCOMMAND --help` exposes each corresponding CLI without Make. Run native commands from the checkout root. A relative `transport_artifact` in a treatment config retains its historical checkout-relative meaning. Use the explicit override when relocating the archive. Count and seed flags override the named JSON only for that invocation. The effective JSON is recorded and the original config stays byte-for-byte intact.

### Native quick start

```sh
make setup
make demo OUT=results/research/demo-first

make verify-characterization TRANSPORT=/path/to/transport.json \
  DIGEST=11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4

make experiment TREATMENT=wb111/B1F25 TRANSPORT=/path/to/transport.json \
  OUT=results/research/bounded \
  RESEARCH_ARGS='--calibration-count 2 --evaluation-count 8 --calibration-seed 117031 --evaluation-seed 117032'
make analyze OUT=results/research/bounded-summary \
  RESEARCH_ARGS='--run results/research/bounded'
```

Open `demo.json` to see each paired arrival's prior, sensed features, posterior, terminal force, delivery outcome, net reward and modeled seconds. `synthetic-transport.json` contains the disclosed joint rows. The immediate controller queries no tactile reading. AdEPT compares stopping and probing using the existing economic backup and chooses its final force from the posterior. The default exercise makes a real grasp selection for all 16 arrivals in each policy.

### Research image

The dedicated `research` image uses the same locked branch and scientific source as native execution. It carries plotting dependencies, the checkout research drivers and frozen configuration metadata. It omits the development group's Pytest, Ruff and Pyright, Node.js and uv. Expanding the minimal runtime would burden simulation-only users, and reusing dev would package a toolchain unrelated to research execution. The standalone command starts in `/app` and uses the same Python orchestrator as Make. Docker can build a different architecture using `PLATFORM`, with WP2's executed research verification on ARM64.

```sh
make build TARGET=research IMAGE=ek505:research
mkdir -p results/research
docker run --rm --network none --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD/results/research,target=/runs" \
  ek505:research demo --output /runs/container-demo

docker run --rm --network none --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=/absolute/archive,target=/inputs,readonly" \
  --mount "type=bind,source=$PWD/results/research,target=/runs" \
  ek505:research experiment wb111/B1F25 --transport /inputs/transport.json \
  --calibration-count 2 --evaluation-count 8 \
  --calibration-seed 117031 --evaluation-seed 117032 --output /runs/container-bounded
```

The container defaults to a non-root numeric account. The explicit UID/GID keeps bind-mounted output owned by the caller. Bind inputs and outputs as separate filesystem locations. The CLI accepts explicit external configuration JSON on the read-only mount, as well as the built-in names. Supply `-e EK505_IMAGE_ID=...` if the calling system has an image digest or ID to record. Its absence is recorded as null. Headless operation uses MuJoCo with GL disabled and the Agg backend for figures. No source mount, display or privileged container is required.

## Artifact lifecycle and scientific compatibility

Every writing command reserves a new directory and uses a separate atomic `execution.json` manifest. It records the operation, profile, source content fingerprint, optional Git revision and image identity, Python/library versions, status, and command-specific input identities. Completed artifacts have a file and directory inventory with SHA-256 file hashes. Existing directories are refused before a run starts. Calibration and evaluation manifests carry the namespaces and seeds, and evaluation ledgers retain paired scenario IDs and private audit truth. `calibration.json` records calibrated rates, residuals and available fixed-sequence inventory. Each driver retains its existing ledger schema. Measurements and evaluator log files remain separate from terminal outcomes.

For `characterize --cell`, each trial reuses the existing headless evaluator and terminal classifier. An evaluator exception fails the run and leaves its trace in the trial directory. It does not enter a physical denominator. Successful completion yields the scenario bank, ordered plan, raw per-trial rows, the joint `calibration` transport artifact, and its logical SHA-256. The frozen production consumer accepts the approved original WB1.8b domain and pin. Newly generated calibration artifacts require researcher qualification before becoming equivalent production evidence. This preserves the production runner's prohibition against substituting synthetic, reduced, or newly characterized rows for manuscript inputs.

`characterize --raw` reassembles the complete archived WB1.8a4 artifacts with their original image, envelope and candidate checks. The rebuilt logical pin must match the frozen WB1.8b value. `verify-characterization` checks that pin against the supplied artifact, validates the transport and recomputes route durations, cell counts and probabilities. With the original independent counts CSV it also runs the original audit and sensitivity report. `transport.sha256` is a canonical JSON identity. A byte-level file hash is a separate quantity.

Completed runs may be reused for read-only analysis after inventory verification. The orchestrator does not overwrite or resume partial jobs. Re-run to a fresh destination with the same effective settings for deterministic replay. SIGINT and SIGTERM write interrupted status when orderly shutdown reaches the orchestrator. A hard kill can leave `running`, which both analysis and cleanup refuse. Batch analysis requires a completed parent run. Each completed child can be analyzed independently if a different treatment failed. Cleanup validates the recorded exact contents and removes only the selected run. Original archives should be kept outside managed output directories.

## Paper reproduction and result mapping

A researcher can reproduce the figure stage directly from the original 8,330,770-byte submission ZIP. The command checks the whole ZIP hash and each extracted data payload against the recorded profile. For an extracted directory it checks the data payloads individually. The full evidence command expects a restored archive tree containing the historical `outputs/` layout. Its original ledgers and supporting inputs have specific pins in `configs/paper-profile.json`. The render stage needs no transport artifact when using the compact CSV archive alone.

```sh
# Figure regeneration from exact submitted numeric inputs.
make reproduce SOURCES=/archive/ek505-final-code-submission.zip \
  OUT=results/research/paper-figures

# Rebuild the numeric sources and tables, then render them.
make reproduce SOURCES=/archive/ek505-final-code-submission.zip \
  ARCHIVE_ROOT=/archive/original-tree OUT=results/research/paper-evidence

# Inspect or explicitly run the frozen economic campaign after budgeting it.
make experiments WORKERS=4
make experiments WORKERS=4 TRANSPORT=/archive/original-tree/outputs/wb18b/characterization/transport.json \
  OUT=results/research/frozen-campaign RESEARCH_ARGS=--execute
```

The equivalent command for the final plotting procedures is `python main_results.py --data-dir DATA --output-dir FIGURES`. The equivalent analysis entry point is `experiments.manuscript_evidence.main` with the original archive root and checked stopping audit. The legacy CLI can still run from the original checkout with its historical paths. Use `python -m experiments.manuscript_stopping NEW_AUDIT --only replay` to independently recompute the B1F25 state replay in a restored historical checkout. `--only grids` generates the representative four 101×101 grids and `--only calibration` checks the frozen rate. These are independent validation paths. The WP2 reproduction command uses the pinned original diagnostic tables for them. Optional `--campaign` replaces the 131 economic ledgers used by the analysis after verifying the frozen configurations. The original comparison intervals, compact historical plate data and checked stopping inputs remain required.

Table T1 compares P0 and the calibrated one-probe P1. T2 decomposes mixed-quality commercial preservation. T3 compares the original, refined and independent-calibration B1F25 cases. T4 uses diagnostic groups after the first traction reading. T5 compares newly calibrated penalty settings. T6 checks numerical partitions and calibration variability. Rates are ratios of sums. Paired intervals use 10,000 matched draws with the original seed 1112026 and condition on calibration and the transport evidence.

| Final result | Configurations or original source | Generation |
| --- | --- | --- |
| Apparatus, single and double column | `cartesian-synthetic.json`, `cradle-synthetic.json`, `transport17.json` | `analysis.manuscript_apparatus.export_apparatus` via `main_results.py`. |
| T1, nominal mixed-quality tradeoff | WB1.11 `A3`, P0 and P1 | `manuscript_evidence` reads the A3 paired ledger and writes `T1.csv`. |
| T2 and `A-preservation` | WB1.11 `A3F25`, P0 and P4, 512 paired arrivals | `manuscript_evidence` writes T2 and `A-preservation.csv`, then the commission registry renders it. |
| `B-tolerance` | Eleven tolerances each for `A3`, `B1` and `B3`. Use base, `F25`, `F50`, `F150` and the seven WB1.12 `-lK` treatments per population. | `manuscript_evidence` writes `B-tolerance.csv`. |
| `C-mechanical-value`, `S-mechanical-expenditure` | `A1,A2,A3`; WB1.11 `A3F25` and `B1F25` with WB1.12 `-low/-mid` variants | `manuscript_evidence` writes `C-priors.csv` for the two plot modes. |
| T3, pristine policy comparison | `B1F25,B1F25fine,B1F25seed` in WB1.11 | `manuscript_evidence` writes `T3.csv`; the observed and refined ledgers retain their original distinct calibration settings. |
| T4, `E-stopping`, `F-decision-relevance`, `G-modalities` | `B1F25` ledger, checked state/candidate replay and representative grid. Figure G uses the selected continuation candidates. | `manuscript_stopping` and `manuscript_evidence` produce T4, `E-stopping.csv`, `F-states.csv`, `G-waterfall.csv`. |
| `S-signed-continuation`, `S-modality-workpieces`, `S-blind-informed` | Same B1F25 diagnostics, signed grid, continued workpieces and blind/informed decomposition | `manuscript_evidence` writes `E-signed.csv`, `G-individual.csv`, `information-split.csv`. |
| `H-opportunity-cost`, `S-time-regions` | WB1.11 `B1F25` and WB1.12 `B1F25-t05/t15/t30`. Each uses its own calibrated rate. | `manuscript_stopping` produces grids. `manuscript_evidence` writes `H-time.csv`, `H-regions.csv`. |
| T5, `failure-penalty`, `drop-penalty` | `A3,B3,B1F25,A3F25,A3F50,B3F25,B3F50,B3F150` and WB1.12 standard penalty variants, with the plotted subsets fixed in source CSVs | `manuscript_evidence` writes T5 and copies the verified WB1.12 `failure.csv`, `drop.csv` from `wb112_sources`. |
| T6, `partition`, `calibration` | Standard/refined pairs and `*seed` checks in the frozen list. Plotted cases include `A3F50,B1F25,B3,edge` and their variants. | `manuscript_evidence` writes T6 and carries checked `resolution.csv`, `calibration.csv`. |
| `noise`, `common-time` | `A3F25,B1F25` and matched WB1.12 `-s05/-s20`, `-h05/-h12` runs | `wb112_sources` supplies checked `noise.csv`, `common.csv`. |
| `retention` | The 150-cell WB1.8b outcome counts | `wb112_sources` supplies checked `physical.csv` from the original transport. |
| `probing-regime` | WB1.11 `MC00`–`MC66` diagnostic map with six calibration and 24 evaluation arrivals per point | `wb111_design`, `wb111_analysis` and `wb112_sources` supply archived `map.csv`. This 49-point map is a supplemental artifact outside the 131 full-size ledger runs. |
| `S110-unrestricted` | WB1.10 `cost15,nominal,cost80` with voluntary diversion | `wb110_runs`, archived summaries and contrasts, and `analysis.manuscript_legacy_plates` from its frozen CSV. |
| `S111-susceptibility`, `S111-grade-multipliers` | WB1.11 `C1,A3,C3,C4,C5` and `mild,A3,severe` | Original WB1.11 summaries, checked plate CSVs and the supplemental handling-loss CSV. `analysis.manuscript_legacy_plates` redraws them. |

The numerical inputs behind every plot are exported as CSV with corresponding vector PDF and raster PNG. Both apparatus layouts also provide editable SVG. Historical figure data may be regenerated using the earlier runbooks, with the pinned numeric CSVs as the inputs to paper plotting.

## Compute, storage and distribution

The historical campaign used 128 calibration states and 512 evaluation arrivals per treatment. The frozen list therefore has 16,768 calibration-state entries and 335,360 recorded policy rows, including P3's repeated comparator. There are 268,288 actual policy/arrival executions after excluding P3 reuse. Wall times in the 131 historical treatment ledgers total 5.45 hours of per-treatment elapsed time. The 2,987 accepted archived physical runs record 46,390 worker seconds in aggregate, with stage medians of 16.07 and 15.62 seconds. Budget approximately 13 occupied core-hours for 3,000 physical trials at those rates plus orchestration, rejected work and I/O. Summed economic elapsed time is a first approximation of another 5.45 single-worker hours with single-threaded BLAS. On four dedicated workers, ideal elapsed time is roughly 3.25 h for physical and 1.36 h for economic workloads, plus substantial scheduling and machine-dependent overhead. Reusing the original transport removes the expensive physical workload. These estimates assume throughput comparable to the archived measurements and no queue delay.

Measured bounded peak RSS remained below 205 MB. Reserve roughly 0.5–1 GB per full-size economic worker until profiling the selected treatments, and limit workers by chosen RAM and CPU capacity. Reserve at least 2 GB on disk for original plus new ledgers, figure evidence and scratch. Add the original evaluator image and any retained trajectories for a physical rebuild. The original transport JSON is 7,467,054 bytes. The original full-size ledgers total 428,847,214 bytes without archive compression. Original characterization envelopes occupy around 12 MB on disk here, with a 429,817,344-byte historical image tar and separate candidate data. The complete paper evidence and figure result measured about 36 MB. These are local planning estimates only.

The compact ZIP and approved transport individually fit under GitHub's published per-asset limit of 2 GiB. A later release can pair these small assets with a versioned checksummed research-data package containing the original ledgers, supplementary sources, and reconciliation materials. A DOI-backed repository can host a single attributable version of that larger dataset. [GitHub release limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases#storage-and-bandwidth-quotas), [Zenodo DOI documentation](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/).

The checkout lacks an explicit project license. Release decisions require confirming rights and the selected license for code, derived figures, archived data, and any bundled third-party material, along with the manuscript's publication constraints. Historical SCC image exports, logs and deployment files merit a separate contents and redistribution review. Distribute provenance records and checksums with the public dataset. Nothing was uploaded or published in WP2. [Zenodo licenses and rights](https://help.zenodo.org/docs/deposit/describe-records/licenses/).

## Implementation and verification record

The source inventory is `Makefile`, `Dockerfile` and a small README link, `configs/paper-profile.json`, five `experiments/research*.py` orchestration modules, path parameterization in `experiments/manuscript_evidence.py`, an import-compatible entry point in `experiments/wb111.py`, `tests/test_research_orchestration.py` and this document. No model module or original treatment file changed. Numerical scientific semantics still reside in the existing calibration, controller, evaluator and aggregation functions.

```python
if cfg["policies"] == ["P0", "P1", "P2", "P3", "P4"]:
    wb111.run(cfg, out / "evaluation")
else:
    with (out / "driver.log").open("x") as stream, redirect_stdout(stream):
        production.run(target, out / "evaluation")
```

The artifact identity is validated by `Transport` with the caller's independent digest. The wrapper also rederives cell denominators and the outcome-specific route durations. Completion is recorded only after execution and output validation. Analysis requires completion and checks the saved inventory before opening a ledger.

Verification used local Apple Silicon macOS and the Docker Desktop Linux ARM64 VM. Python was 3.12.14 natively and 3.12.16 in the pinned container. Native smoke, physical execution and native analyses used the existing lock. The archived `/private/tmp/ek505-wb18a4` shards and submission ZIP were read-only inputs. SCC submissions were zero, scheduler identities were none and SCC resource consumption was 0 SU. No full manuscript or physical campaign was launched.

### Measured local workloads

Process measurements were taken with a Python wall-clock and child resource counter. The original native timing attempt used `/usr/bin/time -l`, which could not access `kern.clockrate` in the sandbox. The commands below were rerun with the Python measurement wrapper where measurements are shown. Maximum RSS is the largest observed child process on macOS, and excludes Docker VM memory.

| Command | Exit | Observed |
| --- | --- | --- |
| `make experiments` | 0 | Listed 131 frozen treatments without allocating an output directory. |
| `make characterize OUT=/tmp/ek505-wp2/physical-final RESEARCH_ARGS='--cell 1000 0.4 1.5 --seed 1718 --count 1'` | 0 | One SUCCESS, simulated duration 3.75 s and station occupancy 4.0 s. Measured 24.95 s wall, 16.45 s CPU, 93.4 MB RSS, 40 KiB output. Repeated raw physical records matched exactly. |
| `make characterize OUT=/tmp/ek505-wp2/raw-final RESEARCH_ARGS='--raw /private/tmp/ek505-wb18a4 --candidates outputs/wb18a4'` | 0 | Rebuilt 2,987 accepted originals byte for byte. Measured 12.55 s wall, 5.91 s CPU, 111.0 MB RSS, 7,304 KiB output. |
| `make verify-characterization TRANSPORT=outputs/wb18b/characterization/transport.json DIGEST=11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4 RESEARCH_ARGS='--config configs/wb111/B1F25.json --counts /private/tmp/ek505-wb18a4/bernoulli_audit.csv --output /tmp/ek505-wp2/transport-audit'` | 0 | Verified the transport, treatment compatibility, all 150 count cells, and the original audit with zero count or probability discrepancy. |
| `make experiments WORKERS=2 OUT=/tmp/ek505-wp2/batch RESEARCH_ARGS='--execute --research-config /tmp/ek505-wp2/bounded-a.json --research-config /tmp/ek505-wp2/bounded-b.json'` | 0 | Ran B1F25 and B1F25-t05, each with two calibration arrivals and eight evaluation arrivals using seeds 117031 and 117032. The temporary JSONs differed from the tracked treatments only in those bank settings. Measured 10.82 s wall, 9.49 s CPU, 92.1 MB max RSS and 156 KiB output. |
| `make analyze OUT=/tmp/ek505-wp2/batch-summary RESEARCH_ARGS='--run /tmp/ek505-wp2/batch'` | 0 | Saved ten policy summaries and eight paired contrasts. Measured 3.79 s wall, 2.38 s CPU, 108.4 MB RSS and 12 KiB output. |
| `make reproduce OUT=/tmp/ek505-wp2/paper-combined ARCHIVE_ROOT=. SOURCES=/private/tmp/ek505-submission-final.TTcmHU/ek505-final-code-submission.zip` | 0 | Verified 131 ledgers, 655 policy entries and 524 original contrasts. All six T1–T6 table CSVs matched the frozen byte hashes. Wrote 25 PDF, 25 PNG, 23 CSV and two SVG figure exports. The 23 figure CSVs matched those rendered directly from the compact archive. Measured 88.67 s wall, 68.64 s CPU, 204.6 MB RSS and 36,604 KiB output. |
| `make clean-results RESEARCH_ROOT=/private/tmp/ek505-wp2 RUN=cleanup-fixture` | 0 | Removed the completed managed demo selected for the cleanup test. |
| Negative CLI runs for a bad digest, a diagnostic artifact supplied to production, a pre-existing demo destination and `RUN=../ek505-wb18a4` | 2 each through Make | Reported the corrupt digest, incompatible schema, existing destination and invalid selection respectively. No original evidence was modified. |

In the default demo, the immediate controller produced eight successes, five failed pickups, and three drops at 0.051095 modeled value/s. AdEPT took one observation per arrival, committed to a grasp and produced 16 successes at 0.147340 modeled value/s. The artifact is a deliberately small synthetic fixture. The outcomes demonstrate the software's observation-dependent actions and accounting under that fixture.

### Tests added

| Test | Fixture and expected invariant | Observed |
| --- | --- | --- |
| `test_demo_replays_paired_evaluation_with_separate_calibration` | Two fresh directories, the same WB1.6b synthetic terminal fixture, four calibration arrivals at seed 504 and six evaluation arrivals at seed 505. Expect identical scientific JSON, matching policies' scenario IDs, roots within the existing solver bound, fixture digest equality, valid terminal forces, and changed AdEPT posteriors after observations. The same RNG address should produce the same state and observed decisions. | Passed. |
| `test_run_lifecycle_protects_failed_incomplete_and_unowned_paths` | Temporary original directory, generated directory, an added empty directory, symlink, path traversal, deliberate exception and deliberate interruption. Existing and invalid selections must remain protected. Only complete or explicitly failed/interrupted verified output is removable. | Passed. |
| `test_verify_transport_cross_checks_digest_coverage_and_counts` | One mock row created in temporary storage from the approved population parser and the seed-1718 first characterization scenario at `[1000, .4, 1.5]`. A reported success uses 3.75 simulated seconds and 4.0 occupancy seconds from the approved route. The fixture checks validator plumbing only. Expect complete coverage with N=1/B=0, rejection of the old pin after corruption, rejection of a newly checksummed inconsistent count and rejection of a missing record. | Passed. |
| `test_frozen_campaign_plan_does_not_execute` | Dry plan for B1F25 with two workers and a fresh directory, followed by a duplicate treatment selection. The report must retain 128/512 and must not allocate or run anything. | Passed. |
| `test_bounded_wb111_direct_equivalence_and_aggregation` | Same B1F25 config and pinned original transport via direct WB1.11 and WP2. Counts 2/4 and seeds 117031/117032. Compare ledgers exactly after removing elapsed, solver, and policy timing fields, verify 21 fixed candidates, five summary rows and four paired comparisons, then reorder one policy's records and require rejection. | Passed with the original transport restored. |

### Native and container gates

| Command | Exit | Observed |
| --- | --- | --- |
| `make help && make setup && make verify && make smoke STEPS=5 && make demo OUT=/tmp/ek505-wp2/clean-demo` | 0 | Clean source copy without research archives or an existing virtualenv. Pyright had zero errors. Pytest reported 151 passed and eight archive-backed cases deselected. Numerical smoke passed. The measured demo took 4.04 s wall, 2.63 s CPU and 74.7 MB peak RSS. |
| `make check PYTEST_ARGS=` | 0 | Lock, Ruff and Pyright passed. All 159 tests passed, including the original archive-backed checks and the new direct-equivalence test. Four existing MuJoCo flex warnings remained. |
| `make experiment TREATMENT=wb111/B1F25 OUT=/tmp/ek505-wp2/native-single RESEARCH_ARGS='--calibration-count 2 --evaluation-count 8 --calibration-seed 117031 --evaluation-seed 117032'` | 0 | Native single and parallel batch runs produced identical scientific ledgers after removing execution timing and input path. |
| `make figures SOURCES=/private/tmp/ek505-submission-final.TTcmHU/ek505-final-code-submission.zip OUT=/tmp/ek505-wp2/selected-figures RESEARCH_ARGS='--figure A-preservation --figure F-decision-relevance'` | 0 | Exported the two selected publication figures. |
| `make build PLATFORM=linux/arm64 TARGET=research IMAGE=ek505:wp2-research-final` | 0 | Image built from the clean copy. Its dependency check confirmed that Node.js, uv, Pytest, Pyright and Ruff were absent. |
| `make build PLATFORM=linux/arm64 TARGET=dev IMAGE=ek505:wp2-dev-final` and `docker run --rm --network none --pull never ek505:wp2-dev-final make check smoke STEPS=5` | 0 | The offline ARM64 development gate passed 151 tests with eight archive cases deselected. The numerical smoke passed. |
| `make build PLATFORM=linux/arm64 TARGET=runtime IMAGE=ek505:wp2-runtime` and `make smoke-container experiment-smoke smoke-render scenario-smoke characterization-smoke PLATFORM=linux/arm64 IMAGE=ek505:wp2-runtime STEPS=5 RESULTS=/tmp/ek505-wp2/wp1-container-smokes` | 0 | All five WP1 runtime smokes passed. |

The Docker Desktop image sizes reported by `docker image inspect` were 1,135,455,980 bytes for runtime, 1,406,578,875 bytes for research and 1,625,819,564 bytes for dev. The development and research image builds used the same source staging step. The standalone demo and bounded treatment used only the mounts in these commands.

```sh
docker run --rm --pull never --platform linux/arm64 --network none \
  --read-only --tmpfs /tmp:rw --cap-drop ALL --user "$(id -u):$(id -g)" \
  --mount type=bind,source=/private/tmp/ek505-wp2/container-results,target=/runs \
  ek505:wp2-research-final demo --output /runs/standalone-demo

docker run --rm --pull never --platform linux/arm64 --network none \
  --read-only --tmpfs /tmp:rw --cap-drop ALL --user "$(id -u):$(id -g)" \
  --mount type=bind,source=/private/tmp/ek505-wp2/container-inputs,target=/inputs,readonly \
  --mount type=bind,source=/private/tmp/ek505-wp2/container-results,target=/runs \
  ek505:wp2-research-final experiment /inputs/treatment.json --transport /inputs/transport.json \
  --calibration-count 2 --evaluation-count 8 --calibration-seed 117031 --evaluation-seed 117032 \
  --output /runs/bounded
```

Both exited 0. The host observed owner UID 501 on the outputs, matching the invoking user. The scratch directory and host file-sharing layer reported GID 0 throughout. Comparing native macOS and container Linux, the synthetic transport was byte-identical and demo posterior or residual differences were at most `1.11e-16`. The B1F25 scenario IDs, action order, forces, outcomes and realized reward rates matched exactly. The maximum calibrated-rate difference was `6.08e-18`. A stiffness-variance diagnostic near 56,630 differed by `2.19e-11` in absolute units. The largest scale-normalized floating-point difference across the compared fields was `8.89e-16`, consistent with libm and numerical library roundoff across the two environments. Same-platform direct and orchestrated results were exact where timings and file locations were excluded. Existing scientific tolerances were kept in place.

Verification logs and generated fixtures are in `/tmp/ek505-wp2`. The original transport's byte SHA-256 remained `a737ecfa6412c1f1017f22b6c69e0d3bb800ac17170f98b7b1d0d677c83eb224`. The reconstructed file has the same byte SHA-256. Its canonical JSON identity is `11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4`.

### WP3 handoff

Use `make setup`, `make verify`, `make smoke STEPS=5` and `make demo OUT=<fresh-directory>` on clean workers. Build `TARGET=runtime` for the simulation-only image and `TARGET=research` for the public AdEPT image. Retain `TARGET=dev` for containerized gates. Run the standalone demo with offline Docker and only an output bind mount. Keep archive-backed tests and paper reproduction as explicitly provisioned jobs with original pins. Verify native Linux AMD64 as part of WP3. The pre-existing Cartesian instability under AMD64 emulation remains a known limitation from WP1 and its assertion remains enabled. No CI workflow or publication settings were changed.

### Working tree

All 13 WP2 paths are unstaged. Git revision `4b4a9a7` and its history were preserved. The final diff contains only the implementation inventory above. Research archives and generated files remain outside tracked state.
