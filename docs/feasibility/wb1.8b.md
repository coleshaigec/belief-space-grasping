# WB1.8b — Production Characterization and Policy Integration

## Executive disposition

Gate A and Gate B are implemented and verified locally. The production release
candidate uses 2,987 accepted original records and 13 explicit exclusions.
Gate C has a reconciliation-aware transport consumer and variable-length terminal
sampling. A nominal physical policy experiment was not executed because no approved
production nominal experiment configuration was available in this repository.
The existing synthetic policy runner executed successfully as an integration smoke.

## Characterization

Artifact:

- Path: `outputs/wb18b/characterization/transport.json`
- Schema: `population-joint-v1-r1`
- SHA256: `11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4`
- Accepted: 2,987
- Excluded: 13
- Outcomes: 1,550 SUCCESS, 1,244 FAILED, 193 DROP
- Coverage: 141 cells with 20, five with 19, and four with 18 accepted records

The 13 exclusions are split between 11 unresolved endpoint/inconsistent escape
records and two outside verified cradle command-domain records.

The repair bank remains separately documented and is not included in the
production records or trial ledger:

- repair bank: `1100b1fe201fdd87bdeb992e35d565ae61c9a0ed95a8a3586719e4eaf14ce801`
- repair count: 3
- disposition: diagnostic-only

The new `population-joint-v1-r1` schema adds `trial_ledger`:

- `expected`: exact 3,000 production trial identities
- `accepted`: accepted trial identity, stage, index, cell, and scenario
- `excluded`: explicitly excluded trial identity, stage, index, cell, cause, and error
- `repair`: repair identity, count, and `included=false`

The consumer retains support for the legacy `population-joint-v1` complete
Cartesian artifact. The reconciled extension requires the union of accepted and
excluded identities to equal the complete expected ledger. Missing records,
unexpected records, overlap, duplicate identities, repair substitution, and empty
empirical cells are rejected.

Each accepted record remains a joint terminal row. It carries physical outcome,
incremental normal exposure, incremental abrasion work, and terminal workstation
duration. Each cell gives equal mass `1/M` to its own accepted rows. The controller
does not average marginal quantities or resample marginals independently.

## Route accounting

The approved route JSON is
`configs/approved-routes-wb18b.json`:

- reset: 0.25 s
- diversion: 0.50 s
- failed return: 1.00 s
- drop return: 1.00 s
- cleanup: 2.00 s

Independent route calculations are:

- SUCCESS at 3.75 s with robot return: 4.00 s
- FAILED at 2.75 s without robot return: 4.50 s
- DROP at 2.75 s without robot return: 6.00 s
- voluntary DIVERT: 0.75 s

No return is charged twice. Simulator wall-clock time is excluded. The successful
3.75-s duration already includes the return. Residual reset is charged once.

## Policy integration

The variable empirical record support is handled in:

- `src/adaptive_grasping/transport.py`
- `src/adaptive_grasping/controller.py`
- `src/adaptive_grasping/decision.py`
- `src/adaptive_grasping/economics.py`

`TerminalModel` now averages terminal reward and duration over the actual row set
for each hypothesis and grasp action. It does not construct a rectangular tensor
from variable-length cells.

The existing fractional objective remains `E[R]/E[T]`. The common `rho` remains
population-level. Terminal valuation occurs separately for each joint row before
posterior and row averaging.

The production controller does not receive latent stiffness/friction/damage,
future outcomes, or hidden physical trajectories. It receives only the approved
information state and joint empirical terminal support.

## Verification

Commands:

```bash
PYTHONPATH=src .venv/bin/python scc/build_characterization.py \
  /tmp/ek505-wb18a4 outputs/wb18a4 \
  --routes configs/approved-routes-wb18b.json \
  --output outputs/wb18b/characterization

PYTHONPATH=src .venv/bin/python scc/verify_characterization.py \
  outputs/wb18b/characterization/transport.json \
  /tmp/ek505-wb18a4/bernoulli_audit.csv \
  --routes configs/approved-routes-wb18b.json \
  --output outputs/wb18b/characterization/verification

PYTHONPATH=src .venv/bin/python experiments/plot_characterization18b.py \
  outputs/wb18b/characterization/transport.json outputs/wb18b/figures

PYTHONPATH=src PYTHONNOUSERSITE=1 .venv/bin/python \
  experiments/policy16.py outputs/wb18b/policy16-smoke
```

Verification passed:

- 128 full Pytest tests; 4 existing flex warnings
- Ruff lint and format
- 150-cell Bernoulli audit cross-check
- maximum success probability discrepancy: 0
- coverage 141/5/4
- nine missing-outcome sensitivity rows
- no observed force or friction monotonicity exceptions

`make check` remains blocked because `uv` is absent from PATH. Linux ARM64
container smoke was not executed. Pyright requires the established reference
environment and is not reported as passing.

## Experimental status

The existing `experiments/policy16.py` runner executed locally as a synthetic
integration smoke. It produced depth-zero diversion, depth-one/two traction
probing, grasp selection, and numerical lookahead records. It used synthetic
`joint-v1` evidence and is not substantive production evidence.

A production nominal policy experiment is blocked until an approved nominal
production experiment configuration supplies missing priors, valuation, sensor
noise, probe actions, horizon, baselines, and scenario count.

## Limitations

- Missingness may depend on physical operating regime.
- Missing-outcome sensitivity bounds are not confidence intervals.
- Characterization heatmaps are preliminary physical plausibility checks, not
  model validation.
- Repair records are diagnostic-only.
- Synthetic policy smoke is excluded from physical or economic conclusions.
