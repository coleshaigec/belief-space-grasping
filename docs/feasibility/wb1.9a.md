# WB1.9a — Production Experiment Runner

## Status

Implemented:

- Population-level finite-horizon fractional optimization.
- Analytical terminal, probing, delayed-probing, and multi-state verification fixtures.
- Strict configuration-driven production runner infrastructure.
- External production transport digest pinning.
- Separate calibration and evaluation BankSpec namespaces and seeds.
- Evaluation geometry support against the production population.
- Terminal-only, fixed-budget probing, and adaptive optimal-stopping policy interfaces.
- Per-workpiece and aggregate accounting fields.

Not executed:

- No substantive production experiment was run because no researcher-approved
  nominal production experiment configuration was supplied.
- No reliability baseline was implemented because no approved reliability objective
  or stopping rule exists.
- No MuJoCo characterization or additional campaign was initiated.

## Fractional optimization

The implementation is in
`src/adaptive_grasping/controller.py::population_fractional_rate`.

For weighted initial states, each entry is
`(weight, value(rho))`, where `value(rho)` is the finite-horizon Bellman value
for that initial observable state. The function solves:

```text
Psi(rho) = sum(weight_g * V_N(s0_g; rho)) - rho * h0
```

using SciPy Brent bracketed root-finding. A positive common overhead is charged
once outside the population value recursion. The function rejects weights that
do not sum to one and requires nonnegative, finite population weights.

The existing `terminal_rate` remains the terminal-only population utility.
The new function adds the complete finite-horizon adaptive Bellman value.

## Analytical fixtures

The controller tests verify:

- Terminal-only terminal value `0.40 - rho*2.00`, overhead `0.50`: root `0.16`,
  residual within `1e-12`.
- Adaptive value `0.80 - rho*3.00`: root `0.26666666666666666`.
- Delayed probing is represented by a max of immediate and 3-second terminal
  alternatives; the immediate policy root remains `0.16`.
- Two weighted observable states give a population root rather than averaging
  individually optimized rates.

These fixtures are numerical verification only.

## Production runner

The runner is `experiments/production_experiment.py`.

Required external configuration keys are:

- `transport_artifact`
- `transport_digest`
- `population`
- `grid`
- `prior`
- `mechanics`
- `normal`
- `traction`
- `tiers`
- `cost`
- `overhead`
- `budget`
- `depth`
- `intervals`
- `observation_partitions`
- `probe_forces`
- `grasp_forces`
- `diversion_duration`
- `calibration`
- `evaluation`
- `policies`

The template `configs/production-experiment-template.json` contains all keys
with null values and is rejected as unpopulated.

The runner:

1. Rejects missing/null required values.
2. Loads and pins the canonical transport digest.
3. Requires `population-joint-v1-r1`, production source, and non-synthetic evidence.
4. Constructs the incoming prior and reduced-order model.
5. Creates separate calibration and evaluation BankSpec collections.
6. Rejects evaluation workpieces outside the production population support.
7. Executes paired scenario identities across named policies.
8. Reports per-workpiece and aggregate records.

## Policy interfaces

Supported:

- `terminal`: no probing.
- `fixed`: explicit fixed probe sequence and probe count.
- `adaptive`: existing finite-depth Bellman controller.

Reliability-oriented behavior is rejected unless a separate researcher-approved
objective and stopping rule is supplied.

## Accounting

The runner reports:

- Number of workpieces.
- Total reward and operating time.
- Reward rate.
- Mean reward and cycle duration.
- Physical throughput.
- Physical terminal outcome counts.
- Voluntary diversion count.
- Probe count and modality count.
- Grasp-force selection count.
- Commercial grade distribution.
- Incoming and final damage summaries.
- Incremental normal and abrasion exposure.
- Policy runtime.

Simulated workstation time remains separate from policy computation runtime.

## Verification

Executed locally on macOS ARM64:

```bash
PYTHONPATH=src .venv/bin/python -m pytest -q \
  tests/test_controller.py tests/test_scc.py

PYTHONPATH=src .venv/bin/ruff check \
  src/adaptive_grasping/controller.py \
  experiments/production_experiment.py \
  tests/test_controller.py tests/test_scc.py

PYTHONPATH=src .venv/bin/python \
  experiments/production_experiment.py \
  configs/production-experiment-template.json /tmp/wb19a-template-reject
```

The focused suite passed 20 tests. The full suite passed 130 tests with four
existing flex warnings. The template command rejected with exit 1 because
`transport_artifact` was missing.

`make check` remains blocked by missing `uv` on PATH. Linux ARM64 reference
verification and container smoke were not executed.

## Remaining decisions

The nominal production configuration must supply:

- incoming population/joint prior/damage law,
- mechanical parameters,
- observation covariance and partitions,
- probe force sets, durations, and history propagation,
- tiers and commercial values,
- diversion cost,
- common overhead,
- budget and depth,
- intervals,
- calibration/evaluation seeds and counts,
- approved baseline names and fixed probe sequences.
