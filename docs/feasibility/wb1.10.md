# WB1.10 • Final stylized economic experiment

[Results briefing](wb1.10-results.md) · [Approved nominal](../../configs/wb110/nominal.json) · [All treatment inputs](../../configs/wb110) · [Complete tables and records](../../outputs/wb110)

## Authority and provenance

The WB1.10 instruction approves the WB1.9b candidate as a **stylized normalized investigation**. The earlier provisional status in [WB1.9b](wb1.9b-parameters.md) is superseded only for these experiments. Biological, sensor, damage and economic inputs are modeling assumptions. No industrial calibration or external biological validation is implied.

Started on main at b4a6d4047038778a477e23019cfc8e2538cce36d. Candidate file SHA-256 7fc9fe8eac3b479e891d23870d130c0e3899c4f5a544f5916742bb282fa4e3e7. The nominal copy differs only in its label and has SHA-256 61d384bf6d5fbf8d1394298543855e244ea212b6fa23f0568372e7544bce1816. No changes to the runner, estimator, optimizer, valuation or simulation models. The new scripts drive those existing implementations and analyze their outputs.

The unchanged WB1.8b transport file has canonical sorted compact JSON SHA-256 11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4. The stored file bytes hash to a737ecfa6412c1f1017f22b6c69e0d3bb800ac17170f98b7b1d0d677c83eb224. See [reconciliation](wb1.8b.md) and the verification directory alongside transport.json. The ledger contains 3,000 original attempts. Thirteen invalid records are excluded from both counts and denominators. The three repair records are diagnostic only. Totals are 1,550 successes, 1,244 failed pickups and 193 drops. Each of 141 cells has 20 accepted records, five have 19, and four have 18. All 150 cells contribute. Within a cell, each accepted record has equal probability, with no imputation. Missingness may depend on the physical regime.

## Physical reference and modeling assumptions

|Quantity|Setting and status|
|---|---|
|Reference geometry|Ellipsoid diameters 60, 50, 40 mm times one U[.98,1.02] multiplier. Density 1000 kg/m³. Mass is density times 4πabc/3 for semiaxes a,b,c. X and Y independently uniform within ±.2 mm, Z 22.5 mm, yaw U[−.02,.02] rad, zero roll and pitch.|
|Reference handling|Passive cradle, 54 mm probe approach, 60 mm preclosure, 85% bilateral admission. The physical reference data use the generalized bond plant and original classifier conventions. No new physical runs.|
|Kernel|Stiffness k in {500,750,1000,1250,1500} N/m, friction μ in {.2,.3,.4,.5,.6}, grasp force in {.5,.75,1,1.25,1.5,2} N per jaw. Geometry and pose are averaged within cells. The kernel omits preceding probe history, scalar memory and pose changes. This is an approximation.|
|Incoming quality|Assumed uniform mass .04 on each of 25 mechanical pairs, scaled Beta(1,1) damage on [0,.4], Gaussian copula correlation −.6 between the underlying stiffness quantile and damage latent normal.|
|Mechanics proxies|γ=1, τ=.2 s, p=2.7, reference strain .1, β=1 s⁻¹, η=10 J⁻¹. The exposure convention follows the reference plant. A scalar predictor replaces mesh mechanics for probing.|
|Normal N|.35 or .70 N per jaw. Approach, hold and recovery (.35450,.50050,.27500) s, total 1.13 s. No slip.|
|Traction T|.20 or .35 N per jaw. (.38225,.94675,.30100) s, total 1.63 s. Relative sliding .002644 m per jaw. Both profiles approximate intermittent contact with the WB1.7a near_mid loading block.|
|Observations|Compression error SD .0002 m. Traction also observes tangential reaction with SD .02 N. Traction covariance in m and N is [[4e−8,2e−6],[2e−6,4e−4]], correlation .5. Matched additive Gaussian likelihoods. No empirical bias adjustment.|
|Value and cost|W0=1 full-value unit. Thresholds .2,.4,.6 and grades I–IV worth 1,.6,.2,.05. Exact threshold equality enters the lower tier. Diversion cost .50, common overhead 4 s. Both normalized economics and quality thresholds are assumed.|
|Approved routes|Station reset .25, diversion .50, failed and drop returns 1 each, cleanup 2 s. The resulting total terminal occupancies are success 4, failed pickup 4.5, drop 6 and voluntary diversion .75 s.|
|Numerics|256 interpolation intervals per stiffness. Depth and budget 2. N cuts (.6,1,1.5,2) mm. T compression cuts (.4,.7,1) mm and transformed reaction cuts (.06,.12,.18,.24,.30) N. Calibration 32 and evaluation 512.|

## Model and decisions

The public state consists of observed geometry and mass, joint mechanical posterior b, a predicted triple (x,Ln,Ls) for each hypothesis, and remaining probes. Individual true mechanical properties, incoming damage and simulator state are private. At arrival the triples vanish and the prior is common. Realized truth is retained for audit after actions. See [WB1.9b mathematics](wb1.9b.md) for the code-level derivation.

For per-jaw force F, initial memory decays freely over approach. During active hold x(t)=γF/k+(x_start−γF/k)exp(−t/τ). End-of-hold compression is F/k+x(t). Memory decays again during recovery. Integrate [(F/k+x)/(2b_geom ε_ref)]^p over the loaded hold only, with b_geom the jaw-axis semidiameter. Traction adds 2μF times relative slip in joules. Model reaction is 2μF. Exposure never decreases. For each terminal commitment sample one joint record (outcome, ΔLn, ΔLs, duration) from the true cell. Add both increments to the probe totals. Work estimates and equivalent scalar strains are uncertain proxies.

Ordinary final damage is 1−(1−D0)exp(−βLn−ηLs). Drop sets final damage to one while retaining both exposures. Success receives W(D), voluntary and forced diversion receive W(D)−Cd, and a drop receives .05. No negative reward is clipped. There are no discretionary retries. Charge overhead once plus every executed probe duration plus the terminal duration. No computational wall time enters the economic denominator.

For a hypothesis, marginalize D0 analytically using the stiffness-conditional CDF. At hazard A the probability of remaining strictly below d is G_k(1−(1−d)exp(A)). Weight the three probabilities by the successive value differences and add .05. Apply this nonlinear value for each joint record separately before averaging. For each terminal action g, S(b,M;ρ)=max_g bᵀ(r_g(M)−ρt_g), with diversion included. M denotes hypothesis-conditioned history.

* Terminal-only chooses S immediately.
* Fixed N .35, fixed T .20, and fixed N .35 then T .20 execute every prescribed probe and optimize a single terminal decision. These sequences were prescribed, not optimized among all fixed designs. Calibration accumulates masses w_path,θ=bθ product_j L_j(cell_j|θ), maximizes terminal reward minus time separately for each path using its unnormalized weights, sums those maxima and subtracts ρ times the mandatory duration.
* Adaptive uses V0=S and Vn=max(S, max_a [sum_q p_q V(n−1,b_q,M'_a;ρ)−ρh_a]). No immediate probe revenue or damage fee. Stop on grasp or diversion. Replan after every actual continuous reading. Terminal actions precede probes in ties within 1e−12.

Hypothetical cells include both tails. For Cholesky factor L of the traction covariance, cut y1 and y2−(L21/L11)y1. Conditional cell mass is the product of normal CDF differences in these decorrelated coordinates. Prediction is shared across sensor branches for a given action. Normalize bθ times likelihood within each live branch, or equivalently use homogeneous backups. Real sensing uses continuous Bayesian log-likelihood updates. Each policy obtains one common ρ by solving mean_i V_i(ρ)−ρh0=0 over public calibration arrivals, with the family-specific V. The symmetric bracket expands from ±1. Brent absolute tolerance is 1e−12 and the residual acceptance criterion is 1e−10. The largest absolute residual across 70 solutions was 1.44e−12. Finite partitions and the finite calibration population distinguish these calibrated rates from continuous-observation evaluation performance.

## Prespecified design and pairing

The six distinct main runs share one nominal control. cost15 and cost80 replace only Cd. overhead05 and overhead12 replace only h0. independent replaces only the copula parameter with zero. The 32-workpiece seed is 19131, calibration namespace 3. Evaluation uses 19132 and namespace 2 for every run. The 20-workpiece reference bank uses 1718 and namespace 1. The five policies in each run share identical physical inputs, prior, economic assumptions and evaluation identities. No evaluation outcomes inform calibration.

PCG64 uses addressed streams. The incoming stiffness quantile U, conditional friction uniform and independent latent shock Z are shared across treatments. Damage quantile is Φ(r Φ⁻¹(U)+sqrt(1−r²) Z) mapped through the inverse marginal. Setting r=0 preserves primitive draws and the marginal law but changes realized damage. All scenarios, k and μ were checked by index. Evaluation noise is addressed by (4,2,index,0,probe ordinal) and terminal sampling by (4,2,index,1,0) under the evaluation seed. Shared noise innovations need not produce equal observations. Shared terminal randomness need not select the same outcome or row across distinct cells.

The primary metric is total realized net reward divided by total modeled operating seconds. This equals mean reward times workpieces per second. The latter includes all completed cycles, including diversions. It is distinct from successful deliveries per second. All 512 cycles contribute, including drops, forced diversions and unfavorable net returns.

For each bootstrap replicate draw 512 complete evaluation indices with replacement. Use exactly those indices for every policy and paired treatment. Compute the two ratios of resampled sums and then subtract. Report the 2.5 and 97.5 percentiles using linear interpolation over 10,000 replicates, NumPy PCG64 seed 1102026. The primary contrast is adaptive minus terminal. Secondary contrasts subtract each prescribed fixed policy. All intervals are pointwise, without multiplicity adjustment. No evaluation reoptimization, calibration resampling or resampling of the physical kernel occurs inside the bootstrap. Zero-width intervals arise when both policies take identical actions for every arrival. They do not imply certainty outside this experiment.

## Numerical and calibration sensitivity

The fine runs use only the observation cuts from configs/wb19b-refine.json. Each finite gap is bisected, leaving 8 N and 6×10 T cells instead of 5 and 4×6. All other inputs, including seeds, remain fixed. At nominal economics both partitions select immediate diversion. At high cost adaptive ρ rose from .04465065 to .04595755, or 2.92695%. At the **same coarse ρ**, the refined tree increased the .35 N traction continuation value by .01212037 normalized units per arrival. This raised the population root residual from approximately zero to .01212037. All 32 initial choices were still .35 N traction. The immediate terminal vectors were unchanged. Finer partitioning permits more distinct contingent decisions and raises modeled information value. The realized controller already uses continuous readings under both settings.

Three adaptive action histories changed, including two changes to probing and three to terminal decisions, with one outcome change. Probe actions rose from 514 to 516. Successful deliveries fell from 410 to 409 and diversions rose from 79 to 80. Net reward was 217.1 in both, and total time rose from 4718.07 to 4718.08 s. Observed rate changed by −9.75e−8. Neither equality of these rates nor small root residuals demonstrate convergence of the underlying value function. Fixed traction's calibrated rate rose 3.68% while its realized rate fell by .000100. See sensitivity.csv for all action changes.

A separate comparison held the main cuts fixed and raised calibration to 128 for nominal and cost80. Seed 19131 extends the first 32. Seeds 110031 and 110032 use independent calibrations. These extra seeds are a diagnostic choice. They use the original evaluation bank. High-cost adaptive ρ ranged from .04464781 to .04465326 across the three larger banks. Nominal remained .06315789. All five policies kept identical evaluation sequences relative to their respective main runs in all six calibration checks. Three seeds do not identify the sampling distribution of optimized rates.

Runtime is measured per process on the local Mac, two concurrent treatment processes, one BLAS thread each. Reported whole-run times include setup and exclude writing JSON. Nominal took 33.65 s and its refinement 19.98 s, high cost took 80.72 s and its refinement 23.06 s. These wall times include competing load. A separate sequential check of the same 32 root decisions at a common rate measured 19.53 versus 21.37 ms per nominal root and 19.32 versus 21.80 ms per high-cost root. The end-to-end figures are unsuitable for inferring a speedup from refinement. See resolution.log. Calibration timing, online evaluation and total time appear separately in summary.csv.

## Tables and archive guide

All paths below are relative to outputs/wb110. The [manuscript brief](wb1.10-results.md) contains the main comparison. The machine-readable tables are part of this specification.

* [summary.csv](../../outputs/wb110/summary.csv) contains 70 rows with treatment and policy keys, separate calibrated and realized rates, residual, percentile limits, total and mean reward and time, throughput, probes, negative net reward counts, timing and all counts. Initial and final damage, normal exposure (s) and abrasion work (J) each include mean, sample SD, minimum, median and maximum. Probe-only mean damage change uses the pre-terminal cumulative exposures obtained by subtracting the sampled terminal increments and applying the irreversible law from the actual D0.
* [frequencies.csv](../../outputs/wb110/frequencies.csv) gives counts, denominators, conditional shares and events per workpiece for outcomes, commercial grades, probe count, modality, probe command and grasp command. Share is blank if the conditioning event never occurred. Grasp counts include failed and dropped attempts.
* [contrasts.csv](../../outputs/wb110/contrasts.csv) holds all 56 adaptive-minus-comparator estimates, percentile bounds and bootstrap SD. [dependence.csv](../../outputs/wb110/dependence.csv) contrasts independent damage with the matched nominal bank. [sensitivity.csv](../../outputs/wb110/sensitivity.csv) gives rate and action changes for every secondary calibration or resolution run.
* mac/RUN/production-experiment.json contains the full configuration and all 2,560 paired cycles for each run. The private truth fields are post-execution diagnostics. History includes actual commands, continuous measurements and durations. Use scenario_id for pairing. arm-nominal and arm-cost80 are platform replays only. Never pool repeated evaluation identities as new samples.

## Figure captions

The figures directory contains vector PDF and 400 dpi PNG versions. All treatment points are discrete. Horizontal offsets separate overlapping markers. The plots show no interpolated experimental regimes.

1. **Physical reference outcomes.** Each column fixes stiffness and each tile fixes friction and grasp force. Rows give probabilities of delivery, failed pickup and drop among valid original trials. Labels are rounded percentages with zeros omitted. At .50 N all 498 accepted attempts failed pickup under this apparatus and protocol. The 2 N command yielded 431 deliveries, 19 failed pickups and 47 drops among 497 attempts. These counts characterize the reference plant only.
2. **Alternative handling.** Panel A gives the policy rates for three costs at 4 s overhead. Panel B subtracts each comparator from adaptive. Marker color in B identifies the comparator. Whiskers are pointwise paired-bootstrap percentile limits for the corresponding rate or contrast.
3. **Workstation overhead.** Same encoding at cost .50. Larger fixed occupancy reduces overall throughput but makes incremental probe time a smaller share of a cycle.
4. **Economic decomposition.** Horizontal positions show mean net reward and physical throughput for each policy and single-factor setting. Multiply the two quantities to obtain the economic rate. Independent denotes r=0.
5. **Adaptive stopping.** Counts in A give zero, one and two probes, in that order. Counts in B give normal and traction actions. An arrival can contribute twice to B.
6. **Commercial grades and terminal outcomes.** Each bar represents all 512 arrivals. Grade IV includes all drops and any severely damaged non-drops. Forced diversions retain the failed pickup label.
7. **Numerical sensitivity.** Panel A compares calibrated and realized adaptive rates. Panel B shows adaptive minus fixed traction with paired 95% intervals. Panel C shows observed evaluation time. High cost denotes .80. A/B/C after 128 identify seeds 19131, 110031 and 110032. The complete nominal seed results are in the tables.

## Independent checks and reproduction

Run from repository root on Python 3.12 with uv. Use a fresh destination for new runs. The runner refuses to overwrite existing treatment directories. The only parallel execution is independent local treatment processes.

```bash
uv sync --locked
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PYTHONPATH="$PWD/experiments/volumetric" make check
root=outputs/reproduce110
.venv/bin/python experiments/wb110_runs.py "$root"
.venv/bin/python experiments/wb110_analysis.py "$root"
.venv/bin/python experiments/wb110_figures.py "$root"
.venv/bin/python experiments/wb110_resolution.py "$root"
.venv/bin/python experiments/wb110_verify.py "$root"
.venv/bin/python experiments/verify_commission.py "$root"
```

To audit the delivered results alone, run the last two commands with root=outputs/wb110. For fresh ARM64 comparisons use bash outputs/wb110/arm-reproduce.sh after generating the fresh Mac results, then run verify_commission.py on outputs/reproduce110. This script uses the repository Dockerfile and a separate locked test layer. No cluster service is needed.

* Regression on Mac and Linux ARM64 passed 140 tests each with four existing flex compilation warnings. Ruff, formatting, Pyright and the ARM64 reference smoke passed. Logs include regression.log, arm-tests.log and arm.log.
* verify_commission.py checks the approved digest and ledger counts, same-index truth, action completeness, predictions of the actual sensor draws, independently integrated scalar exposure, terminal row selection, duration, grade, salvage and net reward. It reads all 35,840 Mac cycles and 5,120 ARM64 replay cycles. Maximum absolute discrepancy 1.88e−15 rounded up, tolerance 1e−11. Both ARM64 action and outcome histories matched. See replay.log.
* wb110_verify.py checks label-only control changes, treatment keys, counts and paired identities, then uses direct index resampling instead of multiplicity matrix products for all 10,000 replicates. The maximum point and interval discrepancy was 1.23e−15 rounded up against tolerance 1e−12. See bootstrap-check.log.
* The input ledger, route parameters and original qualifications remain in [WB1.8b](wb1.8b.md). Numerical checks do not resolve uncertain incoming distributions, contact or sensing discrepancies, mesh-dependent jaw work, omitted conditioning, small characterization samples or the practical accuracy of the assumed commercial schedule. Results describe the specified model. They do not establish industrial performance or food safety.
