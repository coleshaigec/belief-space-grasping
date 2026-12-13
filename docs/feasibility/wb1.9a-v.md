# WB1.9a-V — Integration corrections

## Corrections

- Calibration planning states now use the independent `calibration` scenario
  namespace. Public `arrival(...).observe()` data are used directly; no
  evaluation `Station` is used for planning.
- Scenario namespace `calibration` has namespace key 3. Characterization key 1
  and evaluation key 2 remain unchanged.
- `TerminalModel` uses the approved diversion duration 0.75 s. Common workstation
  overhead 0.50 s is added once outside the Bellman terminal-duration recursion
  and once only by the population fractional objective.
- Fixed-budget policies execute their prescribed probes, then use terminal-only
  economic optimization. Their population reward rate is optimized separately.
- Terminal and fixed histories include probes and selected terminal action.
- Probe modality counts now count executed probe actions.
- Population fractional root finding expands sign-changing symmetric brackets,
  evaluates sign changes, and rejects nonfinite or unbracketable objectives.
- The root objective and cache reuse one immutable `TerminalModel` instance for
  all planning and root evaluations.

## Engineering verification

The real production artifact was executed through
`experiments/production_experiment.py` using
`configs/production-verification-wb19av.json`.

This is explicitly engineering verification, not a production research
experiment or physical validation.

Artifact digest:

```text
11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4
```

Actual output:

- Terminal-only rho: 0.52
- Terminal-only residual: 0.0
- Fixed-normal rho: 0.5246612498025152
- Fixed-normal residual: 0.0
- Adaptive rho: 0.52
- Adaptive residual: 0.0
- Realized engineering policy reward rates:
  - terminal 0.52
  - fixed normal 0.3548387096774193
  - adaptive 0.5199999999999999
- Fixed policy executed 4 probes across 4 workpieces.
- Adaptive and terminal policies executed zero probes.

Run times:

- Terminal 0.021619875 s
- Fixed 0.024673875 s
- Adaptive 0.066329916 s

The configuration and output are preserved in the archive.
