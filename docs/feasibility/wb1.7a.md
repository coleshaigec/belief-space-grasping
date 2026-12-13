# WB1.7a randomized physical qualification

The researcher superseded fixed geometry. The [decision register](../specifications/controller.md) retains the three-dimensional population-averaged kernel. This small local screen recommends settings for review. It does not estimate probabilities, establish worst-case guarantees, or approve production parameters.

## Candidate values for WB1.7b

* Draw one common size factor S uniformly on [.98,1.02]. Full dimensions in mm are S(60,50,40). This tests similar ellipsoids and leaves independent shape variation outside the verified domain. Density 1000 kg/m³ gives mass 20π S³ g, range 59.13684–66.67767 g. The reference mass at S=1 is 62.831853 g.
* Independently draw centre x and y uniformly in [−.2,.2] mm, set z=22.5 mm and use yaw uniform in [−.02,.02] rad with zero roll and pitch. [Configuration](../../configs/population17-synthetic.json) uses SI. Seed 1705 and 128 candidates are qualification provenance only. Five order statistics were simulated. Reuse the existing indexed generator with independent evaluation and characterization namespaces.
* Retain the candidate k=[500,750,1000,1250,1500] N/m, μ=[.2,.3,.4,.5,.6] and per-jaw Fg=[.5,.75,1,1.25,1.5,2] N for pilot consideration. Keep real terminal failures. The .75 N setting and most combinations remain untested. Preserve P at 60 mm, including no-probe handling as in WB1.6b. Use the existing parabolic path and guarded return. Retain the 50 mm minimum commanded jaw centre z.
* For probing, recommend testing 54 mm approach openings, 60 mm withdrawal, with N=[.35,.70] N and T=.35 N per jaw first. Treat T=.20 N as conditional on demonstrating timely bilateral engagement. A 54 mm approach improved the worst tested .20 N case. Do not assume uninterrupted sliding or that switching probe opening leaves P invariant. The 54 mm contrasts end after T. A future pilot should include a post-probe terminal contrast under this convention. No evidence here requires narrowing the size range further.
* Fixed reference settings for reproduction are 3×3×3 flex, 48 tetrahedra, volume-lumped mass, generalized bonds, γ=1, τ=.2 s, edge damping .25, dt=.00025 s, support μ=.4 and [existing cradle](../../configs/cradle-synthetic.json). The three-axis tensor integrates over scenario IDs, with one joint record per cell and scenario. The bank size, seed, outcome classifier and any required recovery/forced diversion time following failure need explicit production decisions.

## Methods and observations

[seat17.py](../../experiments/volumetric/seat17.py) uses ascending size ranks 0,1,64,126,127 (zero-based). Each upstroke follows N, then P follows T without reinitialization. [approach17.py](../../experiments/volumetric/approach17.py) repeats three paired N,T cases with only probe approach opening changed. Initial configuration is set via MJCF before compilation. Orientation, velocities, bond memory and accumulated exposure evolve continuously. There are no corrective pose resets. The actual scale controls mesh spacing, nodal mass, inertia reference, opposite-pole width and strain normalization. The earlier physical evaluator used a fixed 5 mm strain divisor even for scaled specimens. Using .1 times each material diameter restores the existing strain definition. Historical evidence was left intact.

[report17.py](../../experiments/volumetric/report17.py) checks inverse-rotated compiled extents and summed mass against each sample within 10⁻¹² SI. All eight passed with zero initial contacts. Continuous sampled clearance was positive, minimum 8.77314 mm, and no rigid pad contact was detected. At .25 s seated COM ranges were x −.591 to −.288, y −.592 to −.030 and z 20.590 to 21.554 mm. Weighted rigid alignment composed with initial rotation gave seated rotation-vector z from −.01433 to .03102 rad. Both size and pose vary across these samples, so their separate causal effects are unidentified. All five sampled initial x offsets happened to be negative. Positive x and the full pose box lack trajectory verification.

|Case|Width mm|k, μ|N, T, P per jaw in N|N/T bilateral seconds|Minimum upward-stroke support N|T bilateral %|Slip mm|P evidence|
|---|---:|---|---|---|---:|---:|---:|---|
|low|49.006|500, .2|.35, .20, .50|.29550/.58525|.491|65.83|2.234|abort .64025 s|
|small|49.033|1250, .4|.70, .35, 1.50|.33650/.77275|.227|96.33|2.686|destination|
|mid|50.105|1000, .4|.70, .35, 1.25|.36700/.80400|.298|96.08|2.657|destination|
|large|50.973|750, .3|.35, .20, 1.00|.35425/.67875|.522|94.83|2.775|abort .80950 s|
|high|50.994|1500, .6|.70, .35, 2.00|.38675/.82425|.153|95.75|2.516|destination|
|near_low|49.006|500, .2|.35, .20, —|.43875/.82950|.481|95.75|2.750|—|
|near_mid|50.105|1000, .4|.70, .35, —|.50050/.94675|.299|96.08|2.644|—|
|near_high|50.994|1500, .6|.70, .35, —|.52025/.96750|.165|95.75|2.518|—|

Bilateral means both inward jaw reactions exceed 10⁻⁶ N. Seconds count actual samples at dt, including any interruptions. All approach intervals [0,.25) and final 20 ms were unloaded to that tolerance. Memory was nonzero at every subsequent action boundary and exposures never decreased. At each terminal force ramp the measured gap was 60 mm to numerical precision. The three destination trajectories reached peak COM z of 120.1–120.9 mm without obstruction and ended at x 302.4–304.1 mm. Aborts reached only 20.59 and 22.60 mm peak z. Both remain in the record without imposing a new drop versus failed-pickup classifier. Destination is a trajectory screen, not an economic label.

T uses a 3 mm upward command over [.65,.95) s and returns through 1.25 s. Positive support persisted throughout both directions. Slip integrates normal-load-weighted magnitudes of contact tangential relative velocity over the upstroke. Positive numerical work and slip support sliding, with upward-stroke work .151–1.034 mJ. Load-weighted slip can include unilateral samples. The 60 mm low case lacked bilateral contact for the first 93.25 ms. All other cases engaged by stroke onset with individual interruptions up to .50 ms. In the three 54 mm contrasts, slip restricted to bilateral samples was 2.624, 2.537 and 2.457 mm in low, mid and high order. These are mesh-dependent diagnostics. A continuous two-jaw Coulomb approximation remains provisional. No fit or independent abrasion calibration was made.

## Timing and observation disposition

N and T each start with .25 s settling followed by a .10 s target ramp. Release begins at .75 and 1.25 s respectively. A .10 s ramp down plus .28 s withdrawal gives N=1.13 and T=1.63 s. The probe approach change uses the same settling time. P occupies 2.75 s plus 1 s destination return where executed. The simulated totals for NTP are 6.51 s for destination returns and 5.51 s for aborts. The abort sequence lacks a complete alternative-processing/reset route. Do not price that partial time as a complete regenerative cycle.

Use explicit unloaded approach, active hold and free recovery in [Protocol](../specifications/reduced-plant.md). For a reproducible analytical timing check, (.45,.20,.48) s gives N=1.13 s. Starting x=.001 m, τ=.2, γ=1, k=500 and F=1, the hold ends at x=.001 exp(−.45/.2−1)+.002(1−exp(−1)). Only .20 s incurs normal exposure. Both reduced paths match to 10⁻¹⁴ exposure and 10⁻¹⁵ m. This is a unit fixture. For a provisional 54 mm timing sensitivity case, use the measured near_mid first bilateral time and cumulative loaded seconds, assigning the remainder to recovery. N=(.35450,.50050,.27500) s and T=(.38225,.94675,.30100) s. This compresses intermittent load into one block, ignores force ramps and samples at the end of the effective hold. A common exact physical hold independent of size and force was not observed. Use the recorded load traces for replay. A production feature timestamp and reduced loading approximation still require approval.

All normal windows [.60,.65) s were bilateral for 200/200 samples. At each pre-step sample use actual per-jaw average F and δ=F/k+x, evolving x over the next step with the WB1.6b scalar replay. Measure total envelope closure 2b+1 mm minus inner gap. The old two-probe comparison retains memory between actions. No actual load trace becomes online controller information.

|Case|Measured mm|Replayed mm|Excess mm|
|---|---:|---:|---:|
|Historical first|.491281|.577671|.086389|
|Historical second|.377342|.466834|.089492|
|low|.666592|.813356|.146764|
|small|.716450|.767946|.051496|
|mid|.924356|1.001900|.077544|
|large|.527664|.648337|.120673|
|high|.641519|.701132|.059613|
|near_low|.936800|1.099469|.162669|
|near_mid|1.111363|1.189700|.078337|
|near_high|.749765|.811358|.061594|

Valid bilateral windows and aligned actual loads do not resolve the discrepancy. Supported network mechanics, asymmetric reactions and differing deformation definitions remain plausible causes. Conclude the bounded investigation with documented model discrepancy. No observation correction, noise change, parameter fit or additional characterization prerequisite follows.

## Verification locations

The archive contains the two scripts' raw XML, compiled mesh properties, sampled histories, action summaries and audits under outputs/wb17a/run. The first five JSONs predate explicit logging of the probe opening and terminal force. Use seat17.py and commanded traces for those values. See verified.txt for individual loads, work, timing, seating and residuals. [Tests](../../tests/test_population17.py) verify deterministic generation, density and clearance arithmetic, timing and population-averaged artifact identity, sampling and incompatibility rejection. The bound on unseated lateral reach uses |y|+√(b²+a² sin²(.02))+.5 mm <27 mm. It does not bound the post-contact moving envelope.
