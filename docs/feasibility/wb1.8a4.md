# WB1.8a4 production characterization reconciliation

## Executive disposition

**Blocked by unresolved acceptance and assembly inputs.** The original production
population is structurally intact, but it is not release-ready without approved
reconciliation of the 13 numerical failures and explicit route-duration values.
No `population-joint-v1` transport artifact is generated here.

## Evidence and reconciliation

The completed campaign evidence is local in `/tmp/ek505-wb18a4` and persists in
`~/ek505-characterization/wb18a4`. The original batches contain 2,987 valid and
13 invalid principal-trial records:

| Batch | Valid | Invalid |
|---|---:|---:|
| first10 | 1,492 | 8 |
| next10 | 1,495 | 5 |

The independent Bernoulli audit reports 150 cells, 20 distinct scenario IDs,
no duplicate scenario ID within a cell, zero scenario/result mismatches, and
141/5/4 cells with 20/19/18 valid trials. It reports 1,550 SUCCESS, 1,244
FAILED, and 193 DROP outcomes. It excludes the repair bank and is not a production
release calculation.

The repair bank contains three valid records and no invalid envelope:

| Repair index | Cell | Outcome | ΔLn s | ΔLs J | Simulated s |
|---:|---|---|---:|---:|---:|
| 0 | (1500, 0.2, 2.0) | DROP | 0.033999050079890555 | 0.0037176868896039877 | 2.75 |
| 1 | (500, 0.6, 0.75) | SUCCESS | 0.24839923557575927 | 0.0005922568281049242 | 3.75 |
| 2 | (500, 0.6, 0.5) | FAILED | 0.005618694597029825 | 0.0032880181838311124 | 2.75 |

The third row's `work` value is 0.0032880181838311124 J in the repair record;
the table intentionally does not infer a replacement role.

The repair population has bank identity
`1100b1fe201fdd87bdeb992e35d565ae61c9a0ed95a8a3586719e4eaf14ce801`.
It is a separate two-scenario, three-trial diagnostic bank, not an approved
reconciliation population for the production 20-scenario bank. There is no
existing source rule that authorizes replacing either all 13 numerical failures
or a named subset. In particular, no `invalid-*` index is replaced by these three
records by the present assembly implementation.

## Pipeline semantics

`prepare` creates a candidate plan in a new directory and does not change
completed evidence. `bind` verifies the candidate, creates `input/bank.json`, and
records reviewed-SIF and source checksums. `merge` strictly requires all 1500
expected stage trials, no `invalid-*` records, exact image/bank/implementation
identity, embedded record checksums, scenario/result identity, and compatible
measurements. `combine` joins exact `first10` and `next10` physical populations
and invokes artifact assembly only with an approved route JSON.

The stage bank identities are
`85298a9...` for `first10` and `3314d0...` for `next10`. Both bind SIF SHA256
`0d2f09d8042d2acfe02305a07dabbcaf1945365270ed2fd411a171b7c9bed45a`.

Numerically invalid trials are infrastructure/incomplete attempts and are not
physical handling outcomes. They contribute to neither B nor N. The production
row count is 20 minus invalid trials per task in the original audit, but repair
substitution is not permitted unless separately approved. The existing
`merge` rejects any invalid record unconditionally.

## Artifact contract

The downstream consumer is `adaptive_grasping.transport.Transport`. It requires
`schema="population-joint-v1"`, complete status, production source,
characterization namespace, exact bank and seed, matching grid/population,
domain metadata, unique trial IDs, exactly one row per Cartesian cell and bank
scenario ID, and an externally supplied expected whole-document digest.

Each terminal row carries:

- `outcome`: `SUCCESS`, `FAILED`, or `DROP`
- `normal`: incremental normal exposure, dimension seconds in the implemented
  unit convention
- `work`: incremental numerical jaw friction work, joules
- `simulated`: simulated physical P duration plus a simulated robot return when
  executed (`2.75` or `3.75` seconds)
- `duration`: station occupancy generated later from approved routes
- `x`, `history`, diagnostics and physical scenario provenance

The field `simulated` is not wall-clock computation time. Wall-clock `seconds`
in shard records is scheduler/evaluator instrumentation and is excluded from
economic rows. Joint terminal rows must remain jointly sampled; independent
marginal averages are not a valid solver substitute.

## Downstream readiness

The following components are implemented and locally tested:

- Bayesian estimation and observation partitioning:
  `src/adaptive_grasping/information.py`
- Hypothesis-conditioned mechanical state propagation:
  `src/adaptive_grasping/information.py`,
  `src/adaptive_grasping/mechanics.py`
- Conditional valuation and renewal accounting:
  `src/adaptive_grasping/economics.py`
- Terminal action evaluation and direct lookahead:
  `src/adaptive_grasping/controller.py`
- Population transport artifact validation and sampling:
  `src/adaptive_grasping/transport.py`
- Baseline and paired policy runs:
  `experiments/policy16.py`
- Scenario bank and population generation:
  `src/adaptive_grasping/scenarios.py`

Relevant tests include `tests/test_information.py`,
`tests/test_economics.py`, `tests/test_controller.py`,
`tests/test_population17.py`, `tests/test_delivery17.py`, and
`tests/test_scc.py`. These verify synthetic and software behavior. They do not
validate a production physical dataset or calibrate an observation model.

The critical path is: approve the 13-trial reconciliation and repair semantics,
approve the five route-duration values, merge strict stage evidence, independently
pin the joint artifact digest, then implement/run a production experiment entry
point that uses the production transport artifact and independent evaluation
bank.

## Verification

Executed locally on macOS ARM64:

```bash
.venv/bin/python scc/audit_characterization.py /tmp/ek505-wb18a4
.venv/bin/python scc/reconcile_characterization.py \
  /tmp/ek505-wb18a4 --output outputs/wb18a4/reconciliation.json
.venv/bin/python -m pytest -q tests/test_scc.py
make check
```

`make check` is required before completion reporting. Container smoke targets
remain an environment/target requirement but no container behavior was changed
by this reconciliation work.

## Researcher decisions

1. Which, if any, invalid original trials may be replaced by repair records.
2. Whether the repair cell at `(500,0.6,0.5)` has authorized production meaning.
3. Whether the separate repair-bank scenario identities may enter the principal
   population bank or remain diagnostic-only.
4. Whether a 13-trial gap causes whole-campaign exclusion or only cell-wise N
   reduction under an approved acceptance rule.
5. Approved values for reset, diversion, failed-return, drop-return and cleanup
   station occupancy.
6. Independent physical/model review of the 85% admission gate and classifier
   validity before a production artifact is named authoritative.

No SCC workload was submitted by this work package.
