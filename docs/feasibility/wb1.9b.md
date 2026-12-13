# WB1.9b • Commissioning economic stopping experiments

## Scope and evidence

Starting commit e30c4be7d4aacc450940877be0f9c6ea2c6a3ca1, main. Local Mac and offline Linux ARM64 runtime checks. No new characterization, remote execution or artifact rewrite. All economic results here are commissioning data. The [parameter register](wb1.9b-parameters.md) identifies the assumptions requiring approval.

The authoritative transport file outputs/wb18b/characterization/transport.json has canonical SHA-256 11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4 using sorted compact JSON. This digest and the manifest's file-byte digest have different purposes. Of 3,000 original draws, 2,987 were accepted (1,550 delivered, 1,244 failed pickup and 193 dropped). Thirteen invalid trials contribute to neither counts nor denominators. Three corrective trials remain diagnostic only. Each of 141, five and four cells has respectively 20, 19 and 18 equally weighted valid records. The [prior reconciliation](wb1.8b.md) and verification/missing-outcome-sensitivity.csv describe missingness, which may depend on mechanical regime. We relied on the accepted reconciliation and verified the artifact, ledger and consumer. We did not repeat the original raw-file reconciliation.

## Mathematical methods

The desired renewal reward rate is E[R]/E[T]. A single rate applies across all observable geometries for a given policy. Time is modeled station occupancy. Each independent cycle has one fixed overhead h0, the sum of all executed probe durations and one terminal duration. No controller CPU time enters T.

Let θ=(k,μ) be a fixed joint mechanical hypothesis and b its public probability. A calibration state contains observed geometry and mass, the configured joint prior, zero workstation exposure and zero recoverable memory, with a finite remaining budget. The simulator retains individual k, μ and incoming damage. Only public arrival information, chosen actions, processed readings and durations inform decisions. Ground truth is logged after execution for auditing. The controller never receives random streams, sampled outcomes or the true mechanical history.

Incoming stiffness is a quantile bin of a uniform variable U. Friction follows its conditional row in the supplied joint prior. With independent standard normal Z, damage is the scaled beta quantile at Φ(r Φ⁻¹(U)+sqrt(1−r²) Z). Integrating the conditional incoming CDF G_k over the stiffness bin removes individual incoming damage from the controller's hypothesis grid. Geometry affects predicted normal strain through diameter 2b_geom. Transport is averaged over characterized geometry and pose within (k,μ,Fg). Dependence on probe history and recoverable state is omitted in this empirical kernel. This remains a reduced model.

For each probe and hypothesis, unload for a seconds, hold per-jaw F for h, then recover for r_t. Let x1=x exp(−a/τ), x(t)=γF/k+(x1−γF/k)exp(−t/τ) during hold. End memory is x(h)exp(−r_t/τ). Integrate [(F/k+x(t))/(2b_geom ε_ref)]^p only during hold to increment Ln. Increment Ls by 2μF times prescribed relative sliding distance. N has zero sliding. No irreversible exposure is reset. Time charged is a+h+r_t. Measurements use mean compression F/k+x(h), plus shear 2μF on T. Candidate errors are additive Gaussian with the specified covariance. Sensor mismatch and contact-envelope bias remain uncalibrated. Neural or continuum state estimation is unnecessary here.

For hazard A=βLn+ηLs, realized ordinary damage is 1−(1−D0)exp(−A). Gross value is W0 times 1,v2,v3,v4 on successive brackets, with equality assigned to the lower grade. For each stiffness, compute q_j=G_k(1−(1−d_j)exp(A)) using strict CDF and stable log-survival bounds. Then
Wbar_k(A)=W0[v4+(1−v2)q1+(v2−v3)q2+(v3−v4)q3].
The controller linearly interpolates a table for each k. For a grasp record add its own incremental exposures before evaluating Wbar. Failed pickup automatically subtracts Cd. Drop forces final damage one and W0 v4 regardless of exposures. Actual exposures are retained. Voluntary diversion uses current valuation minus Cd. No clipping, retries or extra fees. Durations are 4, 4.5, 6 and .75 seconds for success, failed pickup, drop and diversion. Reset and return are already represented. The vectorized terminal model flattens the joint rows, interpolates conditional value by stiffness, overrides drops and subtracts costs per row, then reduces each group by its actual size. Only then average over hypotheses.

For each terminal action g let r_g and t_g be these vectors. S(b,M;ρ)=max_g bᵀ(r_g−ρt_g). The adaptive boundary is S at zero remaining probes. At n>0 maximize over S and each sum_q P(q)V_{n−1}(b_q,M';ρ)−ρh_a, where h_a is the entire probe duration. The earliest candidate within 1e−12 of the best value wins, starting with diversion, ascending grasps and configured probes. Replan after each continuous measurement. The production comparison requires depth equal to budget, so a truncated planning objective cannot be mistaken for the full-horizon calibration.

### Mandatory sequence correction

For a fixed sequence of m probes, set F_m=S. Working backwards, F_j=Σ_q P_j(q) F_{j+1}(b_q,M';ρ)−ρh_j. There is no early termination alternative. An empty sequence gives terminal-only. The previous implementation supplied a single average reading and omitted mandatory time. Both change the root.

Let C be the lower Cholesky factor of the sensor covariance. Cut y1 and, for traction, y2−C21 y1/C11. Conditional standard deviations are C11 and C22, and the means are transformed identically. Multiply Gaussian CDF differences for each rectangle including infinite tails. This retains correlated errors. Let L_qθ be the cell probabilities. Starting with w_empty=b, each extension multiplies w_path,θ by L_qθ. Row sum is path probability, and dividing by this mass gives the path posterior. Skip zero rows. Because dynamics depend on the prescribed action and current prediction alone, the branches share M'. Terminal maximization is positively homogeneous, so unnormalized rows implement exact posterior weighting for the partition.

```python
weights = (weights[:, None, :] * step.likelihood).reshape(-1, weights.shape[1])
weights = weights[weights.sum(1) > 0]
# After all mandatory probes
rewards = weights @ vectors.reward.T
seconds = weights @ vectors.seconds.T
return float((rewards - rho * seconds).max(axis=1).sum()) - rho * spent
```

See experiments/production_experiment.py apply_fixed_sequence, solve_fixed_rate, adaptive_value and execute_policy. Fixed real execution calls the ordinary continuous log-likelihood update after each required action and makes exactly one terminal choice. The adaptive solver reuses controller.scores with per-geometry caches indexed by ordered action prefixes. The caches store mechanics, likelihoods and terminal vectors independent of ρ. A new population solve is used for each fixed sequence. For each policy family solve

    Ψ(ρ) = average_i V_i(ρ) − ρ h0 = 0.

The Brent solver expands symmetric brackets from ±1 by doubling, rejects nonfinite objectives and failed bracketing, uses xtol 1e−12 and checks absolute residual ≤1e−10 in the runner. Positive durations give decreasing objectives. The mathematical root optimizes the partition-based calibration objective. Continuous online updating, finite sampling, value interpolation and discretization mean its prediction need not equal measured evaluation throughput. The maximum absolute observed residual across the seven Mac runs was 1.108e−12.

### Sampling and reporting

BankSpec uses characterization key 1, evaluation 2 and calibration 3. Distinct calibration and evaluation seeds are mandatory. Calibration averages equally over public arrivals, integrating latent hypotheses. Evaluation policies recreate the same scenario index and incoming draw. Noise streams use (4,2,index,0,probe ordinal), terminal sampling uses (4,2,index,1,0) with the evaluation seed. An integer selects one whole joint row in ledger order from that cell. Different actions can have different cell sizes. Sharing the stream does not imply identical physical rows across actions.

Each report includes exact config and identity, transport digest, rates, residuals and timings. Per-workpiece records contain ID, public geometry and pose, private audit truth, initial and final damage, gross and net reward, grade, exposures, terminal increments, outcome and time. The history includes force, reading and time for each probe and a single final decision. Mode counts count actions, so totals may exceed the number of cycles. Throughput is count/ΣT and economic rate is ΣR/ΣT. Use index-matched differences of aggregate rates or resample paired workpieces jointly to assess uncertainty. No uncertainty or superiority claim is made here.

## Verification

[Tests](../../tests/test_commission.py) use absolute tolerance 1e−12. A–C use equal states and rewards (1,−.2), (−.2,.6), (.4,.4) with terminal time 2, overhead .5. Unit-variance Gaussian means −50 and 50 cut at zero give perfect information at machine precision. Wrong-action payoffs were chosen to keep the unobserved optimum .4. A reading of zero gives equal likelihoods.

|Check and purpose|Independent expectation|Observed|
|---|---|---|
|A, information and cost|Half-second probe, E[R]=.8, T=3, rate .266666666666667|.2666666666666666, residual 1.67e−16|
|B, enforce expensive probe|3 s probe, .8/5.5=.145454545454545, adaptive .4/2.5=.16|.1454545454545454, residual 3.89e−16, adaptive .16000000000005518|
|C, maximize after observation|Mean observation .4, conditional mean of maxima .8|.4 and .8|
|D, common rate|Two equally weighted observable cases (R,t)=(1,2),(.6,4), h0=.5. Terminal/adaptive 1.6/7. Mandatory .5 each gives 1.6/8|.22857142857142854, .2285714285714291 and .19999999999999996|
|E, continuity and posterior branches|Four equal hypotheses, two .5 s probes reveal orthogonal bits. Unit diagonal rewards, zero otherwise. 2 s terminal, .5 overhead. 1/3.5|.2857142857142857, residual 5.55e−17. Excess length rejected|
|Physical table reduction|At predicted N .35 then T .20 compare all 150 cells against direct row-by-row means with actual row counts|Max reward or duration error 3.33e−16|
|Portability|Change local regenerated X by 1e−18 m or 1e−7 m. Roundoff should pass, material displacement should fail|Passed both cases|

The two-bit fixture uses a deterministic transition counter to require both actions in order. The real fixed N,T sequences additionally carry actual memory and both exposures through 2.76 s of probing. [Independent audit](../../experiments/verify_commission.py) reconstructs each observed trajectory from the audit fields, independent scalar force integration, noise draws, terminal row selection, damage, grading and time. It checks exactly matched inputs and decisions, with numerical tolerance 1e−11. All 940 Mac and 72 Linux cycles passed, maximum absolute error 2.23e−16 rounded up. The fixture also tests failed pickup, drop salvage and negative diversion rewards when present. The audit shares NumPy and SciPy with the runner. It does not independently validate the experimental assumptions.

Linux initially rejected the bank due to last-place differences in regenerated position and quaternion coordinates. IDs and archived digest matched. The reconciled loader now checks all archived copies per ID, exact order, population, archive bank digest and trial identities. It checks local regeneration against these stored numeric fields with absolute tolerance 8 ulps at 1 (about 1.78e−15 SI or dimensionless). No tolerance applies to either digest. See arm-diff.log. A regression perturbs only local regeneration. No production artifact changed.

Full Mac checks passed including Ruff lint, formatting, Pyright and 140 tests. Linux ARM64 reference smoke, engineering, costly and 140 tests passed. Four compile warnings in each suite concern pre-existing flex passive-force diagnostics. The first Linux test layer omitted Dockerfile from the provenance fixture. A read-only mount corrected the environment. See check-final.log and arm-tests-final.log. The two cross-platform runs agree on every action and outcome and on rates to 1e−11. No new physical characterization was run.

## Economic regimes and commissioning

Let W be expected current gross value and V gross value conditional on guaranteed successful delivery. Immediate diversion beats that delivery if (W−Cd)/(h0+.75) > V/(h0+4), or Cd < W−V(h0+.75)/(h0+4). With equal quality .8 and h0=.5 the threshold is .57778. At Cd=.15 diversion earns .52 per second compared with .17778 under damage-free guaranteed delivery. At h0=4 the cutoff is .325. Larger common overhead reduces the relative advantage of a short diversion, and raising the alternative handling cost also reduces that advantage. Raising W relative to Cd favors the short route when V=W. Delivery damage lowers V, increasing the fee needed for delivery to compete.

For empirical unprobed action g use mean gross Gg, forced-diversion probability pg and mean station duration tg. Compare (Gg−pg Cd)/(h0+tg) with diversion. The first crossing over forces is the minimum positive crossing cost. Under the uniform reference prior and 256-interval grading proxy, W=.8. At 1 N, Gg=.63808431, pg=.4, tg=4.26821053 s. This force crosses first at Cd=.706845, .562743 and .436864 for h0=.5,4 and 12 s respectively. These boundaries compare immediate actions only. Information can justify a delay only when contingent action changes outweigh exposure and time costs. These are conditional calculations, not estimates of market prices. See outputs/wb19b/diagnose.py and regime.log.

### Observed reward per modeled second, Mac

|Configuration|Calibration/evaluation|Terminal|Fixed N|Fixed T|Fixed N,T|Adaptive|
|---|---:|---:|---:|---:|---:|---:|
|Original engineering E|4/4|.520000|.354839|—|—|.520000|
|short, depth 1|4/12|.070175|.055912|.058538|—|.070175|
|coarse, depth 2|4/12|.070175|.055912|.053539|.053587|.070175|
|deep, depth 2|4/12|.070175|.055912|.058538|.049509|.070175|
|costly, depth 2|4/12|.022449|.024600|.036469|.040372|.042529|
|refine, depth 2|4/12|.022449|.024600|.036469|.040372|.042529|
|scale, depth 2|32/128|.033623|.034931|.042929|.039932|.044169|

E reproduced the existing realized figures. Fixed-N now calibrates at .415474765235 with all mandatory time charged. E uses only one force for each modality. The other runs use both forces for each modality and the proposal's proxy mechanics. Short, coarse and deep use Cd=.50 and h0=4. Costly, refine and scale use Cd=.80, the benchmark unprobed expected gross, which makes alternative handling expensive. The 4/12 runs share seeds 19031 and 19032. Scale uses 20131 and 20132. Candidate seeds remain untouched. Only depth and sequences compatible with the specified budget are run.

Adaptive diverted immediately on all 12 deep cases. For costly it took 12 traction actions, then delivered nine and diverted three. For scale it executed 129 traction actions on 128 arrivals, probing twice on one. The final counts were 109 successful, one forced diversion, three drops and 15 voluntary diversions. Both probe types ran in fixed policies. Adaptive never chose normal in these runs. The results demonstrate control flow and economic sensitivity. Small differences in these commissioning rates cannot establish superiority. The physical kernel is estimated from a small number of correlated, matched workpieces across cells. More economic simulation cannot remove characterization uncertainty, exclusion bias, deterministic sensor discrepancy or contact-work mesh dependence.

### Runtime and numerical sensitivity

Mac scale, one process, Python 3.12.14, measured elapsed 5.927 s including .606 s setup and excluding serialization. Linux ARM64 used Python 3.12.16. Timing fields use a monotonic wall clock. Calibration includes root finding, evaluation includes station creation, replanning, simulation and record construction. CSV in outputs/wb19b/metrics.csv provides every run.

|Scale policy|Calibrated rate|Calibration s|Evaluation ms/item|
|---|---:|---:|---:|
|Terminal|.038967|.0055|.571|
|Fixed N|.035626|.0303|1.448|
|Fixed T|.043037|.0316|1.924|
|Fixed N,T|.038454|.0569|2.318|
|Adaptive|.044652|1.1746|24.794|

Using these timings, 32/512 would take about 18 s before serialization, conditional on similar action composition. That is a projection. The unapproved nominal study was not executed. Branch growth is the main cost. Calibration caches geometry-specific predictions and value vectors across root evaluations. Online policy decisions recompute the finite tree because beliefs and mechanical predictions change. No shared data are mutated by hypothetical branches.

|Case|Depth|N/T cells per force|Adaptive calibration s|Adaptive ms/item|Calibrated rate|
|---|---:|---:|---:|---:|---:|
|short|1|5/24|.086|4.87|.063158|
|coarse|2|3/9|.124|19.38|.063158|
|deep|2|5/24|.141|20.08|.063158|
|costly|2|5/24|.204|24.77|.044643|
|refine|2|8/60|.301|26.76|.045950|

Refine inserts midpoints between existing finite cuts (8 normal cells and 6×10 traction cells). The adaptive root moved 2.93% relative to costly, despite unchanged realized rate on 12 items. Coarse versus deep changed fixed traction and two-probe performance. Midpoint checks over all stiffness tables versus direct conditional integration gave maximum sampled absolute values of the interpolation error .010498, .002717 and .001764 for 64, 256 and 512 intervals. They are not uniform bounds. Solver residuals alone do not establish integration convergence. Before drawing conclusions compare finer partitions and tables under the same approved economics, and specify an acceptable effect-scale tolerance.

## Configuration and reproduction

Run from repository root. All files used in the report are included in the review package. The blank template describes required top-level fields. The complete example configs/wb19b-candidate.json supplies the artifact path and canonical digest, population and grid, prior.joint in stiffness-major order, prior.damage and r, mechanics, normal and traction Protocol fields in SI, covariance, tiers, cost, overhead, diversion_duration, intervals, depth and budget. probe_forces maps normal and traction to a scalar or list. grasp_forces must equal the full ordered axis. observation_partitions contains one list of finite internal cuts per transformed feature. calibration and evaluation require count, seed and synthetic=false. In this field false requests the reconciled physical evidence class. The separate provisional label marks the economic assumptions. Each policy has a unique name and family. Fixed policies also supply fixed_probe_count and fixed_probe_sequence of kind NORMAL or TRACTION and force. A mandatory sequence cannot exceed the budget. Logs under mac/ retain full inputs and output files cannot be overwritten.

```bash
uv sync --locked
PYTHONPATH="$PWD/experiments/volumetric" make check
.venv/bin/python -m pytest -qs tests/test_commission.py
bash outputs/wb19b/run.sh outputs/wb19b/reproduction/mac
.venv/bin/python experiments/verify_commission.py outputs/wb19b/reproduction
.venv/bin/python experiments/verify_commission.py outputs/wb19b
.venv/bin/python outputs/wb19b/diagnose.py
```

The archived arm-reproduce.sh uses the repository Dockerfile with a dev test layer and fresh outputs. It runs no remote workloads. The original mac/ and arm-* reports are read-only evidence for review. Compare scientific fields, excluding timings.

**After explicit approval only**, run the candidate unchanged or edit an approved copy and use a fresh output path.

```bash
.venv/bin/python experiments/production_experiment.py configs/wb19b-candidate.json outputs/wb19b/nominal > outputs/wb19b/nominal.stdout
```

All earlier literature qualifications remain in docs/specifications. The contribution concerns economic stopping under uncertain produce mechanics. Neither the Gaussian sensing approximation nor the synthetic economic values have been empirically established.
