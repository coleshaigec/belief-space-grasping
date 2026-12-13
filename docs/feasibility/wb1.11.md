# When to stop probing • experimental methods and decision register

## Scope and provenance

WB1.11 is an exploratory simulation study of a station obliged to attempt robotic handling. The researcher approved this extension after the unrestricted WB1.10 study. The prior campaign remains separate supplementary evidence. No production controller sees the realized stiffness, friction, incoming damage, true mechanical state, random generator or transport record. Private audit data are written by the experiment harness. Configurations are in configs/wb111, results under outputs/wb111. The [results brief](wb1.11-results.md) and machine-readable tables below are parts of this specification.

The sole physical kernel input is outputs/wb18b/characterization/transport.json, canonical compact sorted JSON SHA256 11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4. See [WB1.8b](wb1.8b.md) for provenance. We retained 1,550 deliveries, 1,244 failed pickups and 193 drops in 150 cells. Thirteen invalid originals are excluded from numerator and denominator and three repairs remain diagnostics only. Every empirical probability is conditional on valid original evidence. The same joint record supplies outcome, incremental normal exposure, numerical jaw work and occupancy. Cells integrate over geometry and pose and omit preceding probe history. No physical data were generated or replaced here.

The reference is the numerical WB1.10 configuration with seeds, sizes, policy class and operating domain changed as authorized. Voluntary diversion remains the default option in the general TerminalModel. With grasp_required=true its action and the matching reward and time rows are removed before any backup or calibration. Physical pickup failures still incur 0.50 value units. Terminal seconds are 4, 4.5 and 6 for success, failure and drop. These include the approved station-blocking routes with 0.25 reset, 0.50 diversion, 1 failed or drop return and 2 cleanup where applicable. Common overhead is separate. Unrestricted voluntary diversion takes 0.75 seconds. The simulator and route assumptions provide a numerical reference. All incoming quality, sensing, susceptibility, quality-price and economic values are stylized assumptions without biological or industrial calibration.

## Generative model and public state

* Uniform common multiplier on [0.98,1.02] for 60 × 50 × 40 mm ellipsoids. Mass equals volume times 1000 kg/m³. X and Y independently uniform ±0.2 mm, Z 22.5 mm, yaw uniform ±0.02 rad, zero roll and pitch. The controller receives geometry, mass, initial pose and population law. Each posterior starts at the specified 5 × 5 joint prior, with zero predicted shortening and exposures per hypothesis.
* K in (500,750,1000,1250,1500) N/m, μ in (.2,.3,.4,.5,.6). Independent marginal product for this design. L=(.025,.15,.65,.15,.025), M=(.1,.2,.4,.2,.1), H=(.2,.2,.2,.2,.2). Means 1000 and .4. Variances in respective squared units for L, M, H are (31250,.005), (75000,.012), (125000,.02). For the map blend the variance in grid-index units is .5+1.5α. Multiply its square root by 250 and .1 for the two SDs. M is a separately specified vector.
* Draw independent uniforms U, V, Z. K uses the quantile U, μ the conditional quantile V. With Φ the standard normal CDF, D₀ = low + (high−low) Φ(r Φ⁻¹(U) + √(1−r²) Φ⁻¹(Z)). The hidden D₀ marginal stays uniform. Gₖ(z) averages the strict conditional damage CDF over the U quantile interval for K. Changing K masses changes these intervals when r ≠ 0. Only the population model is public.
* N commands .35 and .70 N per jaw use unloaded approach .3545, hold .5005, recovery .275 seconds. T commands .20 and .35 N use .38225, .94675, .301 seconds and .002644 m relative slide. During constant loading x(t)=γF/k+(x_start−γF/k)exp(−t/τ), γ=1, τ=.2 s. Compression δ=F/k+x. Unloaded x decays exponentially. Normal exposure integrates (δ/(2b·.1))^2.7 over loaded time for geometric semiaxis b. Abrasion work is 2μF times slide, zero for N. Each hypothesis carries its own predictions. Irreversible D=1−(1−D₀)exp(−β Ln−η Ls) with β=1 s⁻¹, η=10 J⁻¹. Drop sets final D=1 while preserving exposures. There is no damage feedback on mechanics.
* Observe end-of-hold δ in m and additionally 2μF in N on T. Gaussian variance 4e−8 m², with T covariance [[4e−8,2e−6],[2e−6,.0004]] in corresponding product units. Controller and generator use the same treatment. Actual updates multiply prior and continuous likelihood in log space. No empirical bias correction. Entropies use −Σ b log₂ b including zero-mass convention. Predicted gain uses the current belief minus probability-weighted cell posterior entropy for the executed command. Realized gain uses continuous updates. After-step averages condition on reaching the step. These are different information resolutions.
* W is 1, .6, .2, .05 over successive brackets starting at 0, .2, .4, .6 inclusive. Threshold equality enters the lower tier. For hazard A=β Ln+η Ls, conditional gross value is v₄ + Σₕ(vₕ−vₕ₊₁) Gₖ(1−(1−dₕ)exp(A)). The lookup uses 256 linear intervals through the last cutoff. Evaluate each joint record before averaging, substituting v₄ directly on drops. Realized gross value uses the exact grade. Net reward deducts .50 only on failed pickup. A treatment can change selected actions and thereby change sampled cells even when the kernel itself remains fixed.

## Policy comparison

For common rate ρ, terminal value S=max_g bᵀ(r_g−ρ t_g), with g in (.50,.75,1,1.25,1.50,2) N per jaw. Predicted mechanics M determine the record-wise expected reward vectors. Each probe a has economic seconds hₐ=protocol.seconds + noncontact. This extra ledger time changes neither mechanical relaxation nor measurements. Station records the augmented duration and the sensor retains physical seconds. No additional damage or monetary fee.

Planning partitions the first observation at (.6,1,1.5,2) mm for N and (.4,.7,1) mm for T. T also partitions y₂−L₂₁ y₁/L₁₁ at (.06,.12,.18,.24,.30) N for lower Cholesky factor L. Integrate conditional Gaussian cell masses L_qθ with full tails. For each nonzero w_q=Σ bθ L_qθ update b_qθ=bθ L_qθ/w_q. Share mechanically identical successors across observation branches. With U_a f = Σ_q w_q f(b_q,M′) − ρ hₐ, each prescribed sequence uses the ordered composition of its operators applied to S. The code multiplies unnormalized branch weights and charges each mandatory duration once. Adaptive V₀=S and V_n=max(S,max_a U_a V_{n−1}). Depth and budget both two. Execute only the root decision and replan with continuous data. This is optimal stopping within a partitioned lookahead model.

For each policy solve mean_cal V(ρ)−ρ h₀=0 over public arrivals by bracket expansion and Brent root finding with 1e−12 absolute tolerance, residual ≤1e−10. Every workpiece faces the same policy-specific ρ. Enumerate all 1+4+16 sequences including repeats, no exclusions. N35,N70,T20,T35 denote hundredths of a newton in code labels. P0 commits immediately. P1 and P2 maximize calibrated roots within their exact lengths. P3 maximizes over all 21. P4 uses adaptive recursion. Ties within 1e−12 prefer shorter then configured product order, with terminal actions before probes in backups. Freeze before evaluation. P3 reuses the identical selected policy's records. Neither its timing nor its workpieces are additional independent data. The comparator is optimal only within this inventory. Adaptive calibration must cover the best fixed root within 1e−10. A realized ranking reversal is allowed.

## Treatment register

Unlisted inputs stay at A3. The 37 unique main treatments share the same controls.

|IDs|Change|
|---|---|
|A1,A2,A3,A4,A5|K/μ L/L, M/M, H/H, L/H, H/L. A1zero and A3zero set r=0 instead of −.6.|
|B1,A3=B2,B3|D₀ uniform [0,.2], [0,.4], [.2,.6].|
|C1,A3=C2,C3,C4,C5|β/η multipliers (.5,.5), (1,1), (2,2), (2,.5), (.5,2). B1C1,B1C3,B3C1,B3C3 cross quality with both extremes.|
|D05,A3,D12|h₀=.5,4,12 s.|
|A3,T05,T15,T30|Extra seconds per probe 0,.5,1.5,3. A1,A1T15,A1T30 repeat 0,1.5,3 with L/L.|
|E05,A3,E20|SD ×.5,1,2. Multiply the entire covariance by the square of that factor.|
|B1,A3,B3 with suffix F25,F50,none,F150|Multiply all three grade thresholds by λ=.25,.50,1,1.50. Thresholds range from (.05,.10,.15) to (.30,.60,.90). This changes grading only.|
|mild,A3,severe|Grade values (1,.85,.6,.30), (1,.6,.2,.05), (1,.35,.10,.01). This changes drop salvage as well as downgrade losses.|

## Pairing and inference

Use 128 calibration and 512 evaluation scenarios with fresh seeds 111031 and 111032. Population and controller agree. Independent scenario namespaces, separate latent draws, observation innovations by probe ordinal and terminal selection stream. Every policy shares each evaluation identity and truth. Treatments reuse primitive uniforms and innovations. Changing the marginal distributions or copula can change the latent draws and changing the grasp can change the sampled record. Do not pool overlapping treatments or diagnostic repeats.

Rate is sum of net rewards divided by sum of modeled seconds, physical throughput is arrivals per second. Compare P4 minus each other policy. Relative difference divides by comparator rate, with no value for a zero denominator. Absolute difference intervals use 10,000 PCG64 resamples with replacement of whole matched evaluation indices, seed 1112026, recomputing both ratios per replicate. Use linear percentile limits .025 and .975. Identical index draws across same-size treatments give coupled changes relative to A3. Intervals condition on fitted roots, fixed sequences, the empirical kernel and assumptions. They do not include calibration uncertainty or numerical error. No multiplicity correction. Identical observed actions can give a degenerate interval.

## Regime study and numerical sensitivity

Map seeds 117031/117032 use six calibration and 24 diagnostic evaluation arrivals per point. All five families and all 21 candidates were retained. Rows below describe grid slots. Runtime is summed per-configuration elapsed seconds including competing local processes, excluding JSON export. It is neither exclusive CPU time nor elapsed campaign makespan.

|Map|Horizontal × vertical|Probing grid points /49|Grid seconds|Added points and seconds|
|---|---|---:|---:|---:|
|A|α × added time|0|143.81|None|
|B|α × λ|18|241.31|11 in 56.69|
|C|λ × mean m|21|365.53|15 in 83.68|
|D|common β,η multiplier × λ|21|462.49|6 in 32.54|
|E|observation SD multiplier × added time|0|423.89|None|

Every axis has seven coordinates. α=i/6 mixes L and H for both marginals. Added time is i/2 seconds. λ runs over .25,.375,.5,.75,1,1.25,1.5. For C use m=.1+i/15 with uniform [m−.1,m+.1], i=0,…,6. Susceptibility and sensing multipliers are .5+i/4. All else at A3. Each plotted square is one evaluated coordinate. The 245 grid positions reference 238 executed runs with 224 distinct numerical settings. Seven slots reused stored results. Integer versus floating literal serialization caused 14 redundant cross-map runs. The table script verifies identical roots and full per-policy records for those duplicates. They supply no independent replication. The grid total counting actual executions once was 1616.38 process seconds, plus 172.91 for 32 new evaluations. The 37 principal runs used 1539.52 process seconds and 14 full diagnostic runs 1947.05. Reference elapsed time was 23.36 s. No SCC resources.

At each point calculate Δinfo=ρ₄−ρ₀ and Δadapt=ρ₄−ρ₃ from calibrated objectives. A separate empirical measure is the fraction of 24 arrivals receiving any probe (1−p₀) and mean count p₁+2p₂. All points happened to be either zero or one for first-probe probability. No categorical decision threshold was imposed. At active coarse points the largest observed mean count was 1.0833. Small samples can miss rare second actions. There was no time or sensing transition to refine in A or E. Additional B points explore α=.25,5/12,7/12,1 and λ=.4375,.5,.625 excluding the existing corner (1,.5). C adds λ=.3125,.4375,.625,.875,1.125 at means .2,.3,.4. D adds multipliers .625,1.125,1.875 at λ=.4375,.625. Exact design and labels in coordinates.json and midpoints.json.

Fine cuts bisect each adjacent finite gap, preserving tails, giving 8 normal and 6×10 traction cells versus 5 and 4×6. A3, C3, T30, B3, B1F25 and A3F50 were refined with original seeds. Diagnostic cases edge (B,5/12,.50), targetC (C,1,.30), targetD (D,2,.50) used full-sized coarse and fine populations. Suffix seed denotes the fine case calibrated at 111091 with evaluation unchanged for edge and B1F25. This targeted selection uses observed behavior. No independent hypothesis tests or global convergence claims. In particular, A3F50 switched P1 and P3 from T35 to T20. At edge P1 changed from T20 to T35, P2 from N35+T20 to T35+N35, P3 from immediate to T35. At targetD P2 reversed T20+N35. See [previous numerical sensitivity](wb1.10.md) for unrestricted evidence.

## Evidence index and verification

Under outputs/wb111, main, maps, edges and resolution each contain one directory per executed case. integration is a 2/4 smoke only. The configuration in each production-experiment.json expands policy IDs into definitions frozen at calibration. The paper tables are [rates.md](../../outputs/wb111/rates.md), summary.csv (1,605 policy rows), inventory.csv (6,741 fixed roots), contrasts.csv (1,284 paired comparisons), transitions.csv (observed grade pairs at each stage, omitted pairs have count zero, conditionals only on occupied origins), coupled.csv, regimes.csv and sensitivity.csv. For probe and grasp commands counts are divided by arrivals, so probe columns can sum above one. Multiply by n for counts. Probe damage and value columns are levels immediately after probing. Delta and loss columns are changes. The expected columns use posterior weights and tabulated quality values and the realized columns use audited latent truth. diagnostics.csv groups P4 by whether the next grade boundary is ≤.02 above latent D₀, farther, or absent, and separately by continuation. This is descriptive post hoc analysis. Rows in different groupings overlap. Calibration_s for P0–P3 is the selected row's root time, not a new fit. Use inventory for the whole enumeration. Wall_s occurs once per case repeated across policy rows.

|Verification and reason|Reference and actual result|
|---|---|
|A, feasible actions|At zero fee, ρ=.2, 16 lookup intervals, unrestricted initial diversion score .65 and post-N35 .506408. It wins against all grasps. Restricted terminal, fixed and adaptive decisions all returned the best legal .50 N grasp on this fixture. See fixtures.log for scores. All independent physical records retained.|
|B, selection|For N,T,NN rewards .6,.8,.8 in 4 s, T wins the .20 tie by order despite an inferior evaluation label. Observed T. Complete inventories and prescribed commands checked exactly for every run.|
|C, time|Perfectly revealing .5 s probe, .8 expected reward, terminal 2 s, common .5 s. Both roots .266666666667 and with 1.5 s extra .177777777778 within 1e−12. Identical matched continuous readings, exposures, damage and terminal record at fixed action.|
|D,E, arrival|Analytical scaled index variances .5,1.2,2 matched to 1e−12, normalization 1e−14. Independent quantile draws and support replay at 1e−12. Conditional midpoint CDF and grade-integral reference integrated over Gaussian stiffness bins for all 5 stiffnesses, three incoming intervals, seven λ and hazards 0,.07 within 1e−10.|
|F, damage and valuation|At D₀=.08, Ln=.1 and Ls=.002, all five scaled results agreed with 1−.92 exp(−.1b−.02e) to 1e−14. For .08→.12 the nominal loss was 0 and λ=.25 loss .4 within 1e−14. Tier boundaries use exact lower grade on equality. Matched mandatory paths agreed physically.|
|G, noise|Each factor .5,1,2 reconstructed both covariance matrices with relative tolerance 1e−14 and log density at the all-.0002 vector against SciPy within 1e−10. Replayed actual generator draws and continuous posterior entropy on the first four records per policy where probes occurred.|
|H, class containment|Across 321 cases the smallest root difference P4−P3 was −2.33×10⁻¹³ rounded outward, within 1e−10. Largest absolute residual across all roots <3.88×10⁻¹². No selection based on evaluation.|
|Ledger and inference|Independent package-free replay of 168,100 policy records including copied P3 rows, integration and ARM repeats, maximum discrepancy <1.78×10⁻¹⁵ against 1e−11. Direct indexed bootstrap versus multiplicity products differed by <5.40×10⁻¹⁶ against 1e−12. Canonical kernel digest, accepted outcomes and record identities checked.|
|Regression|Mac and Linux ARM64 each passed 145 tests with four existing flex warnings. Locked Ruff, formatting, Pyright and ARM smoke passed. ARM A3 and B3 actions and outcomes matched, rates within 1e−11. complete.log, arm*.log, fixtures.log and independent.log are the final evidence.|

The independent numerical references in tests/test_wb111.py and experiments/wb111_verify.py check the transformations and accounting. They do not independently solve a continuous-state optimal policy. Empirical kernel uncertainty, invalid exclusions, limited support in each cell, history omission, sensor discrepancy, proxy strain and mesh-dependent work remain material limitations. The 512 arrivals per condition do not expand the underlying physical trial bank.

## Figure captions

All figures derive from the tables above except the unchanged physical and WB1.10 supplements. Horizontal offsets separate policies. Error bars on rates and paired differences give percentile evaluation intervals.

1. Reference outcome surfaces by K, μ and grasp force, among accepted records.
2. Economic rate and realized entropy change across stiffness/friction dispersion. Companion 02b shows paired gains. Labels list stiffness first.
3. Optimal expenditure, downgrading and rate by incoming damage support.
4. Same comparison across susceptibility multipliers, compression first, with terminal value lost.
5. Mean reward, arrivals per modeled second and economic rate versus common time (a) and extra time per probe (b).
6. Adaptive probe-count shares and paired contrasts. Row labels give the treatment and winning fixed command.
7. Prior and final entropy, realized information gain, commands per workpiece and terminal force shares. G codes use hundredths of a newton.
8. Low and high dispersion crossed with seconds of added time per action.
9. Tolerance response within pristine, mixed and previously damaged populations. Horizontal labels give λ.
10. Downgrade severity with threshold positions fixed. S-noise and S-refinement compare measurement SD and integration resolution. S110 files give unrestricted economics and prior numerical evidence.
* Regime A and E panels give incidence, mean probes, calibrated information and adaptivity gains. B and C replace the last panel with realized gross probing loss. D shows incidence, first modality, mean probes and calibrated gain over commitment. Every active D point starts with traction. Dark outlines mark parameter settings shared with the principal experiments, using map samples here. Stars identify the reference except in C where width differs. Circles are extra evaluations. No interpolation. Differences ≤1e−10 in magnitude display as zero. Axes use rounded ticks, with exact coordinates in regimes.csv.

## Reproduction

Run from an extracted review copy with Python 3.12 and uv. Preserve the archived outputs separately. For fresh runs move the extracted outputs/wb111 directory to a new backup name first and copy back its arm-reproduce.sh. Keep the WB1.8b and WB1.10 inputs in place. Run the following commands in order. The first two economic invocations reproduce the measured reference before other treatments. The batch driver checks for already-completed matching configurations. Run only the analysis, tables, figures and verification commands for an audit of existing results.

```bash
uv sync --locked
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PYTHONPATH="$PWD/experiments/volumetric" make check
root=outputs/wb111
for n in integration A3; do
  .venv/bin/python experiments/wb111.py configs/wb111/$n.json "$root/main/$n"
done
.venv/bin/python experiments/wb111_design.py main maps
.venv/bin/python experiments/wb111_sensitivity.py
.venv/bin/python experiments/wb111_targets.py
bash outputs/wb111/arm-reproduce.sh
.venv/bin/python experiments/wb111_analysis.py "$root"
.venv/bin/python experiments/wb111_tables.py "$root"
.venv/bin/python experiments/wb111_figures.py "$root"
.venv/bin/python experiments/wb111_verify.py "$root"
```

All executions were local. No SCC activity, new characterization, staging, commits or pushes.
