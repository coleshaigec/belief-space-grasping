# WB1.4b • renewal accounting decision record

The researcher approved the reward and time semantics below. Values, susceptibility, timing, population calibration and physical labeling rules remain unspecified. All examples are synthetic. See src/adaptive_grasping/economics.py and tests/test_economics.py. This pure module shares the [approved tiers and initial quality marginalization](incoming-quality.md). No production artifact, filter, policy or solver changes.

## One cycle

The renewal point is commencement of processing one arrival. T = h₀ + Σ t_probe + t_terminal in seconds. Require finite nonnegative components and T > 0. Enter overhead once. Supply measured probe occupancy, including release. Supply one terminal duration including workstation return or recovery appropriate to that outcome. Off-station alternative processing time belongs outside T unless it actually occupies the station. No retry after commitment.

Cycle takes the product's current or final residual W(D) in value units, a nonnegative incremental diversion cost Cd, and a Terminal. A drop writes off gross product value. No direct probe or grasp charge applies. Net reward can be negative.

|Terminal.outcome|Gross|Cost|Net|
|---|---|---|---|
|DIVERT|current W|Cd|W−Cd|
|SUCCESS|final W|0|W|
|FAILED, unsuccessful pickup without drop|final W|Cd|W−Cd|
|DROP|0|0|0|

Simulator errors and incomplete trials have no valid outcome. Reject them upstream and retain their diagnostics. Terminal only accepts members of Outcome. Voluntary diversion requires zero further exposure. Cycle validates durations, summarize returns total gross, cost, reward, seconds, outcome counts, probe count and summed probe time. Summary.rate = ΣR / ΣT. divert_all consumes current residuals and one common baseline timing specification.

## Conditional empirical prediction

For a given action provide a normalized discrete belief pᵢⱼ on (K,μ), current dimensionless exposures Aᵢⱼ and an empirical sequence for each positive-weight hypothesis. Each Terminal contains one joint observation of outcome, incremental Ln (s), incremental Ls (J), terminal duration (s). No new characterization schema or assertion of conditional sufficiency is implied.

    Aᵢⱼᵣ = Aᵢⱼ + β ΔLnᵢⱼᵣ + η ΔLsᵢⱼᵣ
    Vᵢⱼᵣ = 0 for drop, otherwise W̄ᵢ(Aᵢⱼᵣ)
    E[R] = Σᵢⱼ pᵢⱼ Σᵣ (Vᵢⱼᵣ − Cd 1{FAILED or DIVERT}) / nᵢⱼ
    E[t_terminal] = Σᵢⱼ pᵢⱼ Σᵣ tᵢⱼᵣ / nᵢⱼ

expected_terminal returns both means. The prior supplies conditional incoming quality, while mechanical probabilities come from the supplied belief. Assumes conditional initial damage carries no further predictive information about the records given mechanics and supplied history. Equal sample weights apply within each hypothesis. Do not pool rows across hypotheses or evaluate W at an average damage. The known_initial option exists solely for deterministic verification. Hidden individual D₀ must stay outside decision inputs.

## Verification

Synthetic W₀=1, cut points .2,.4,.6 and multipliers .6,.2. Numerical absolute tolerance 1e−14 unless specified. Final verbose results in logs/units-final.txt and logs/arm.txt.

|Fixture|Expected and observed|
|---|---|
|E-T1 pass|Cd=.15. Residuals 1,.6,.2,0 gave .85,.45,.05,−.15 within tolerance.|
|E-T2 pass|With .6 and .15, delivery .6, failed pickup .45 and drop 0. Simulation error rejected by type check, positive diversion exposure rejected.|
|E-T3 pass|.5 + (.2+.3) + 1 = 2 s exactly. Zero probes and overhead with terminal 1 gives 1 s. Negative, nonfinite and zero total rejected.|
|E-T4 pass|(.8,1),(.4,3) give 1.2000000000000002 / 4 = .30000000000000004 value/s, as expected .3. Averaging individual rates would give .466667.|
|E-T5 pass|D₀=0, β=1, η=0, ΔLn=−ln(1−D). Paired successes 0/.5 and 0/.7 give .6 and .5. Both mean damages grade at .6. Replacing second with a drop at zero exposure gives .5. Terminal times 1,3 average to 2. Also tests two hypotheses with .25/.75 belief, unequal row counts, both exposures, r=−.6 and analytical W̄ within 1e−12.|
|E-T6 pass|1,.6,.2 diverted at Cd=.1, h₀=.5 s and .1 s terminal. Gross 1.8, cost .30000000000000004, net 1.5, 1.7999999999999998 s, rate .8333333333333334 vs 5/6.|
|E-T7 pass|Fresh interpreter rejects any MuJoCo import. Three population draws, correlated expected value and diversion accounting executed with no MuJoCo in sys.modules.|
