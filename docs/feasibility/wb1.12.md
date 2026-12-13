# WB1.12 · research methods and plotting reference

Read [the scientific brief](wb1.12-results.md) alongside this document. All statements concern a normalized numerical study. The earlier [model and protocol](wb1.11.md) apply except for the explicitly changed direct consequences and treatments below. Alternative processing remains compulsory on failed pickup and unavailable as a discretionary action. We did not change the physical artifact, random bank, trajectory, exposure equations, Gaussian features or Bayesian recursion.

## What is being priced?

For cycle i let Vᵢ be exact gross commercial value and Fᵢ and Dᵢ the indicators of failed pickup and unintended drop. Let Rᵢ = Vᵢ − C_f Fᵢ − C_d Dᵢ. Here C_d denotes a **drop** cost in this document, encoded by drop_cost. The historical cost field prices failed pickup in the restricted domain and also prices voluntary diversion in the older unrestricted model. W₀=1. A drop forces damage to one and retains gross value .05, giving net .05, −.20 or −.45. Direct costs never enter residual value interpolation, biological damage or the six-second cleanup-inclusive drop route. They can change the choices and hence conditions encountered. The zero default preserves earlier behavior. Success takes 4 s and failure 4.5 s. Cycle Tᵢ includes h₀ once and 1.13 s per normal probe, 1.63 s per traction probe, plus any experimental noncontact time per executed probe. Noncontact time never enters the measurement, exposure or mechanical update.

Controller terminal rewards average each empirical row's conditional residual value and subtract that row's direct cost. The scalar expectation in economics.expected_terminal, Pricing and vectorized controller.TerminalModel implement the same rule. Simulation uses economics.realize and Cycle.cost. Full-damage drops, negative rewards and failed attempts stay in every relevant denominator. The physical kernel uses only accepted originals. All 13 invalid originals and three diagnostic repairs remain excluded. The 150 cells index stiffness, friction and grasp force. An individual terminal draw preserves outcome, both exposure increments and occupancy together.

Given hypothesis hazard A=βLn+ηLs, evaluate expected grade by weighting strict conditional incoming probabilities Gₖ(1−(1−dₕ)exp A) by adjacent tier gaps and adding salvage. The actual grade uses realized damage 1−(1−D₀)exp(−A) except on drop. Commercial λ scales the three thresholds (.2,.4,.6), holding values (1,.6,.2,.05) fixed. Equality enters the lower grade. β=1 and η=10 remain fixed in every new run. A different λ changes the economics of an identical physical path. It does not increase material susceptibility.

## Policies and statistics

Each new configuration uses calibration seed 111031, 128 public arrival states, and separate evaluation seed 111032, 512 paired arrivals. Only geometry, prior, controller predictions and observations enter decisions. The joint prior drives both generation and inference. Within a treatment every policy uses the same scenario identities. Reuse of primitive draws across treatments does not preserve realized mechanical parameters under changed priors. No additional independent evaluation data are claimed.

For each candidate common rate ρ, score each legal grasp by posterior mean row-wise reward minus ρ times expected terminal seconds. Let S be their maximum. At a prescribed probe apply the conditional observation-cell expectation of the successor score less ρ times probe duration. Use the maximum with S only for adaptive stopping. Carry per-hypothesis recoverable memory and exposures into successors. At the final probe score only S. Solve mean calibration score minus ρh₀ equal to zero separately for every sequence and adaptive policy. Use Brent tolerance 1e−12, residual bound 1e−10. P0 commits, P1 and P2 select the best within each length, P3 selects across all 21 candidates and reuses the winning evaluated record, P4 replans with a two-probe budget. Ties within 1e−12 follow shorter sequence then N35,N70,T20,T35 product order. The suffix denotes hundredths of a newton per jaw. Planning uses 5 and 4×6 Gaussian cells for N and T respectively with correlated traction coordinates transformed by the Cholesky factor. Refined counts are 8 and 6×10. Online observations always update continuously. A favorable realized ratio cannot change the frozen comparator.

Net rate = ΣR/ΣT, gross rate = ΣV/ΣT. Failure and drop expenditure rates divide their total direct expenses by the same operating seconds. Throughput = n/ΣT, delivery rate = ΣSUCCESS/ΣT. Product losses are incoming minus post-probe and post-probe minus final gross values. For adaptive a versus comparator b, decompose rate change exactly as

    (V̄a−V̄b)/T̄a + Cf(fb−fa)/T̄a + Cd(db−da)/T̄a + R̄b(1/T̄a−1/T̄b).

f and d are event fractions. This accounting allocates denominator changes to time at baseline mean net reward. It differs from the equally exact gross-rate difference plus the two expenditure-rate savings, where each term uses the policy's own denominator. Neither decomposition is causal mediation. Only the archived acid test holds original histories fixed. Every newly simulated monetary treatment refits roots and sequences.

The paired bootstrap uses the WB1.11 PCG64 multiplicities with seed 1112026. Each of 10,000 replicates resamples 512 complete shared indices and computes both ratios of sums before subtraction. Percentile endpoints at .025 and .975 condition on calibration, numerical resolution, assumptions and the shared physical artifact. They exclude sequence-selection, calibration and plant uncertainty. Degenerate intervals follow identical realized histories. Results are exploratory without adjustment for multiple comparisons.

## Treatment keys

Files in configs/wb112 give the exact parameters. References without a suffix use the original WB1.11 ledgers. WB1.11 cases retained in the summary beyond these contrasts are context only.

* A3, B3, A3F25, B1F25 and A3F50 repeat at failure costs 0 and .25 (suffixes -f0 and -f25) alongside their .50 controls. B3, B1F25 and A3F25 also use failure/drop pairs (.50,.25), (.50,.50), (.25,.25), (0,.50). A suffix -f50d25 means .50 failure and .25 drop.
* B1, A3 and B3 have uniform incoming damage on [0,.2], [0,.4] and [.2,.6] respectively. Retain r=−.6. At each population λ=k/8 for k=2,…,12. Reuse F25, F50, unsuffixed and F150. New -lk denotes k/8. The penalty interaction repeats the four original B3 tolerance settings at (0,0) and (.50,.50).
* B1F25 and A3F25 vary extra time 0,.5,1.5,3 (-t05,-t15,-t30 after baseline), common time .5,4,12 (-h05, baseline, -h12), matched low/moderate/high priors (-low,-mid,baseline) and noise SD .5,1,2 (-s05, baseline, -s20). Each covariance entry scales by squared SD multiplier. Marginal probabilities are (.025,.15,.65,.15,.025), (.1,.2,.4,.2,.1), and uniform for K=(500,750,1000,1250,1500) N/m and μ=(.2,.3,.4,.5,.6). Standard deviations are 176.78, 273.86, 353.55 N/m and .0707,.1095,.1414 respectively.
* The exact targeted list in experiments/wb112_refine.py appends -fine, altering only cuts and label. These supplement the WB1.11 refined controls. They examine changes in policy choice and resolution sensitivity rather than provide new independent samples.

## Evidence and plotting API

The paper can be regenerated from compact tables without importing the simulator or controller. The independent review additionally includes physical and economic record-level provenance. The output root is outputs/wb112.

|Evidence|Meaning|
|---|---|
|acid.csv|Independent fixed-history reconstruction for the 37 WB1.11 operating points × five policy labels. The P3 ledger duplicates its selected policy by design. No recalibration in this table.|
|runs/ID/production-experiment.json|New calibrated candidates, selected decisions, histories, observations and private truth for retrospective verification. Each case preserves 512 paired arrivals per label.|
|metrics.csv|Case and policy keys, input path, measured elapsed times, roots and residuals, economic and information metrics, grade, action and outcome proportions. Prior SDs are absolute. Probe command columns give actions per arrival. Time is modeled in seconds and wall_s is computational.|
|contrasts.csv|P4 minus P0–P3 and P1 minus P0. delta, lo, hi are point estimate and paired bounds. The four signed terms commercial, failed, drop and time sum to delta, as do gross_delta, failed_saved and drop_saved. best identifies the frozen nonadaptive winner.|
|transitions.csv, history.csv|Occupied pairs of grades by stage with joint and conditional frequencies. history is the two adaptive continuation traces flattened to one compact record per arrival for the original and refined case.|
|inventory.csv|All 21 calibrated candidate sequences, including repetitions, with solve time and root residual. Additional adaptive roots appear in metrics.|
|sources/|Compact, checked numerical evidence. sources.json records row counts, SHA256, fields, treatment IDs and provenance. The physical table derives from the approved counts and is independently checked against raw cell membership.|
|outputs/manuscript-figures|The manifest names each constructor, signature, dimensions, caption, experimental IDs and source digest. A figure CSV preserves the supplied table including any comparison filter columns. The index in outputs/wb112/figure-index.md identifies the recommended subset.|

### Python interface

Use Python 3.12 with Matplotlib, NumPy and pandas as pinned in outputs/wb112/requirements.txt. No plot needs LaTeX, an external font, simulator, remote service or optimizer. analysis/manuscript_data.py checks source hashes and fields, aggregates cycles, estimates matched rate differences with a supplied resampling matrix, computes losses, counts, outcome shares and signed economic terms, and constructs sorted rectangular grids. analysis/manuscript_style.py supplies rc settings, categorical colors, markers, line styles and standard sizes in inches. analysis/manuscript_plots.py contains the actual constructors. analysis/generate_manuscript_figures.py provides registry(), generate(results_dir, output_dir, figures=None, formats=('pdf','png')) and main(). Every constructor accepts data explicitly and returns (figure, axis) or (figure, axes) for the heatmap strip. Callers may customize labels, annotations and legends before exporting. The CLI closes each figure after saving.

```python
from pathlib import Path
import matplotlib as mpl
import matplotlib.pyplot as plt
from analysis.manuscript_data import load_source
from analysis.manuscript_style import STYLE, SINGLE
from analysis import manuscript_plots as p

root = Path("outputs/wb112")
with mpl.rc_context(STYLE):
    data, provenance = load_source(root, "tolerance")
    fig, ax = p.plot_commercial_tolerance_probe_count(data, figsize=(7, 3))
    fig.savefig("tolerance.pdf")
    plt.close(fig)
    pairs, _ = load_source(root, "advantage")
    fig, ax = p.plot_policy_advantage_sweep(pairs, against="P3")
    plt.close(fig)
    grid, _ = load_source(root, "map")
    fig, ax = p.plot_probing_regime_map(
        grid, value="info", label="Calibrated gain (value/s)"
    )
    plt.close(fig)
    histories, _ = load_source(root, "B1F25fine")
    fig, ax = p.plot_adaptive_continuation_tree(histories)
    plt.close(fig)
```

The general sweep takes x_column, y_column, group_column, xlabel and ylabel plus optional ax, figsize, legend, interval, zero, connect and marker_size. The probe-count wrapper fixes y_column. Tolerance, penalty, timing and uncertainty wrappers preset meaningful columns. Advantage sweeps filter P4 against the requested comparator and take existing absolute percentile endpoints. Discrete lines guide the eye only. Map inputs use x, y and value column names. Supply nominal=(x,y) only for an in-domain reference. The map uses actual positions, no interpolation, and rejects missing grid cells. The equal-width diagnostic map has no nominal WB1.11 point. Physical heatmaps use categorical columns at six distinct force commands and five friction rows. The probability scale is shared across stiffnesses. Each conditional chart is a simulated success fraction rather than a pure force-retention model. The continuation tree requires unique scenario IDs and a common initial command, derives both levels from observed histories and prints the paired gain over P3. Unlisted possibilities are rejected rather than silently pooled.

### Reproduction

From an extracted review copy use existing ledgers for the plotting-only path. Select a new output directory to avoid overwriting earlier exports.

```sh
python analysis/generate_manuscript_figures.py --results-dir outputs/wb112 --output-dir regenerated --format pdf png
python analysis/generate_manuscript_figures.py --results-dir outputs/wb112 --output-dir selected --figures commercial-tolerance adaptive-continuation
```

For complete economic regeneration use the locked repository environment. Use a fresh workspace with the archived WB1.10, WB1.11 and WB1.8b inputs and no existing WB1.12 run directories. The experiment runners skip matching completed directories. Generated ZIP files must have fresh names. The ARM script expects an available local Docker environment. None of this is needed by the instructor.

```sh
uv sync --locked
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg
mkdir -p outputs/wb112 configs/wb112
.venv/bin/python experiments/wb112_acid.py
.venv/bin/python experiments/wb112_runs.py
.venv/bin/python experiments/wb112_refine.py
.venv/bin/python -m experiments.wb112_analysis
.venv/bin/python experiments/wb112_sources.py
.venv/bin/python experiments/wb112_verify.py
PYTHONPATH="$PWD:$PWD/experiments/volumetric" make check
bash outputs/wb112/arm-reproduce.sh
.venv/bin/python analysis/generate_manuscript_figures.py --results-dir outputs/wb112 --output-dir outputs/manuscript-figures --format pdf png
.venv/bin/python experiments/wb112_submit.py
```

The instructor archive contains a generated single file and the canonical analysis modules, compact data/sources, README, pinned requirements, the figure index and the generated outputs. Consolidation uses the module bodies with local imports removed and identical registry functions. The independent extraction check invokes both implementations in isolated Python, prohibits socket operations and simulator imports and removes the modular copy before the standalone test. It compares manifests including dimensions and axes, exported numerical CSVs and decoded PNG pixels. PDF structure and vector content are checked separately from metadata.

### Verification record

The research directory contains 67 new standard-resolution runs and 13 targeted refinements. Combining 51 previous ledgers with those 80 runs produces 655 policy rows, 655 contrasts and 2,751 sequence calibrations. The 335,360 policy-level rows include paired arrivals and repeated controls. They are not independent arrivals. Each principal treatment uses 512 distinct evaluation identities. The table and captions are in outputs/wb112/figure-index.md. The exact callable argument lists for generic helpers and wrappers are in outputs/wb112/api.md.

* tests/test_wb112.py exercises full-damage drops against .05 minus the fee at 10 seconds including overhead. The equally weighted terminal fixture gives (.55−fee)/2 at 5.25 seconds excluding common overhead within 1e−14. Independent fee calculations for mandatory and adaptive planning gave .03925079329497575 and .05073260429245023 respectively. Both solver outputs matched at printed precision with root tolerance 1e−10 and rate tolerance 1e−12. See test.log.
* For successful .8 in 2 seconds and failed .6 gross in 4 seconds with charge .5, the observed net and gross rates matched .9/6 and 1.4/6. Deliveries and cycles matched 1/6 and 2/6. Losses matched .1 and .2 per workpiece. Versus successes worth .2 and .8, the two single-index replicates gave interpolated bounds −.163125 and .288125 within 1e−14.
* Unsorted coordinates produced pristine (.5,0) and (1,1). A vertical interval at .5 had endpoints −.2 and .15. The explicit grid gave rows [1,2] and [3,4]. The four-arrival tree returned two continuations and one normal second action. Tests reject mispaired and incomplete inputs and verify the source digest and figure export.
* Local macOS and reference Linux ARM64 suites each passed 153 tests with four warnings. Container smoke and the B1F25-f50d50 cross-platform check passed. All five policy histories and outcomes matched, and realized and calibrated rates agreed within absolute 1e−11. See arm-match.log, arm-tests.log and finalcheck.log. These tests do not turn the stylized model into empirical validation.
* The independent replay in experiments/wb112_verify.py recomputes economic, timing, grid and source quantities and uses 10,000 direct paired index resamples to check adaptive intervals. Run python outputs/wb112/verify_fixed.py for the additional P1 versus P0 endpoints. See verify.log and fixed-verify.log. The source audit is anchored to the earlier accepted transport artifact and raw historical economic ledgers. No additional physical trials were run.
* All 23 rendered figure designs were visually reviewed. The calibration plot uses a ring and a smaller filled square so nearly coincident seeds remain visible. Coincident series at zero or one can overplot, especially at the failure-cost origin. Read the exported tables for exact values. Extracted modular and consolidated runs matched the figure-level CSV bytes, axis metadata, declared dimensions and decoded PNG pixels for all 23 figures. Both passed the PDF header, end marker and absence-of-raster-image checks. PDF metadata bytes were not compared. The offline check uses the local Python dependencies in isolated interpreter mode. It is not a clean system installation test. See submission.log.

Independent replay completed 17,554 ledger and calibration checks with maximum discrepancy 1.78×10⁻¹⁵. All 262 additional fixed interval endpoints agreed within 5.40×10⁻¹⁶.
