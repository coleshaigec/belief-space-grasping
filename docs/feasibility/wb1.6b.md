# WB1.6b local verification

[Decision register](../specifications/controller.md) · [test oracles](../../tests/test_controller.py) · [paired experiment](../../experiments/policy16.py). The review archive contains outputs/wb16b/evidence, raw run files and two historical WB1.6a comparisons. All experiments are local and non-production.

## C4, C5 and G1

[Five histories](../../experiments/volumetric/closure16.py) use the nominal workpiece, cradle-synthetic dimensions, 27 nodes, 48 tetrahedra, 0.25 ms steps, γ=1, τ=.2 s, bond damping .25, jaw/support friction .6/.4, N and T .35 N per jaw and P 1.5 N unless indicated. Initial lift 2 mm. NNP means consecutive normal probes then transport. Retain the WB1.4 screen only. No production outcome label is assigned.

|History|Minimum clearance mm|Gap at grasp onset mm|Bond memory norm before P|Seconds including destination return|
|---|---:|---:|---:|---:|
|P|8.774717|60|0|3.75|
|NNP|8.774241|60|.00018448|6.01|
|TP|8.774382|60|.00020052|5.38|
|N at 750 N/m, .25 N|8.799996|—|—|1.13|
|N at 1250 N/m, .45 N|8.797768|—|—|1.13|

C4 pass. All stepped gaps positive, no unintended robot–pad contacts. Tested transport commands spanned 50–150 mm vertically. Adjacent floats below and above 50 mm reject and accept respectively. Compiled model test checks 8.8 mm within 10⁻¹⁴ m and rejection before altering control. Diagnostics-off P replay exactly matched the archived pre-return final array. Initial runs preceded extraction of the common return function from Audit.finish. Historical raw JSON thus omits the separate 1 s return field. The guard replay includes it. Return ends at 60.0117 mm actual gap, tracking a 60 mm target. This evidence applies to the specified apparatus and trajectories only.

C5 pass. First physical gap 54 mm, command 60 mm. At the 250 ms end of settling, maximum gap error 4.86×10⁻¹⁷ m. Evidence verify.py checks 10⁻¹² m and s, uninterrupted nondecreasing exposures and nonzero post-probe memory. Before P the (Ln,Ls) pairs were (0,0), (.000606916,.000007661), (.00162273,.00200467). Duration arithmetic matches the reduced protocol totals within 10⁻¹⁴ s in test_o7_c5. This checks time accounting only. An effective constant hold cannot reproduce every ramp.

G1 pass. Seed 505, 128 evaluation indices, same joint distribution as the 2×2 test below. Exactly 128 distinct IDs with deterministic repeated sampling, one nominal geometry and mass, two stiffness and two friction levels, 128 distinct initial damages and negative sample stiffness–damage correlation. Existing copula regression tests retain the quantitative marginal checks. No inference about larger or smaller specimens.

## P5 force and observation audit

O6 pass. Two equal 12 mm thick jaws at 62 mm centre separation give 50 mm inner gap. Equal 18 mm jaws at 68 mm give the same answer. Compression relative to 51 mm is 1 mm in each case within 10⁻¹⁵ m. In the actual XML the jaw centre offsets are ±6 mm beyond the two signed slide distances, so the two positive q coordinates already sum to the inner gap. Compiled geometry confirms within 10⁻¹⁴ m. No additional thickness subtraction is appropriate. The unloaded material width is 50 mm. Two .5 mm collision margins give a 51 mm envelope. Feature δenv=51 mm−gap measures total diametral closure, half of it per side only under symmetry. Material shortening instead compares opposing material poles against 50 mm. Neither pole motion nor initial support indentation is zeroed at first contact. Free motion or unilateral contact can produce a negative envelope reading.

O7. [qualify.py](../../experiments/volumetric/qualify.py) logs pre-integration coordinates and contact reactions from that step. Left and right inward magnitudes use opposite world y signs. Sum is L+R. Effective scalar per-jaw load F=(L+R)/2 only when both exceed 10⁻⁶ N. [observe16.py](../../experiments/volumetric/observe16.py) compares command-only and measured replay. [report16.py](../../experiments/volumetric/report16.py) now samples active δ=F/k+x before advancing x by dt with KelvinSLS. No bilateral contact gives free recovery and a zero active-feature placeholder. Each normal sequence preserves x through approach, ramp from .25 to .35 s, 200 samples over [.60,.65), release from .75 s and recovery until 1.13 s. The independent recurrence x′=x exp(−dt/τ)+γF(1−exp(−dt/τ))/k agrees within 6×10⁻¹⁸ m against 10⁻¹⁴ m tolerance. Synthetic timing test uses .6/.4 N at k=1000 for .2 s then .1 s free. Expected first .5 mm, second .5[1+(1−exp(−1))exp(−.5)] mm, both within 10⁻¹⁵ m.

|History|Command, L, R, F in N|Envelope mm|Pole mm|Command replay mm|Old measured replay mm|Aligned mm|Aligned minus envelope mm|
|---|---|---:|---:|---:|---:|---:|---:|
|Historical cradle first|.35,.420,.271,.346|.491281|.477043|.630092|.577812|.577671|+.086389|
|Historical cradle second|.35,.409,.274,.341|.377342|.365680|.632842|.467103|.466834|+.089492|
|Historical flat first|.35,.346,.345,.345|.547711|.525682|.630092|.580428|.580290|+.032579|
|Standard first|.35,.447,.235,.341|.380289|.366441|.630092|.457409|.457127|+.076838|
|Standard second|.35,.412,.270,.341|.377027|.365173|.632842|.466251|.465981|+.088954|
|Soft|.25,.273,.018,.058|−.017682|.107362|.600088|.080106|.080013|+.097695|
|Firm|.45,.541,.343,.442|.440621|.423307|.648095|.501280|.501022|+.060401|

Each trace NPZ stores time, command, L,R,F, gap, envelope compression, pole shortening, pre-step x, command replay, old and aligned replay in SI. Historical mean x was .232159 and .125689 mm. First end x=.063762 mm decayed to .018268 mm at second ramp onset. The old prediction already used actual loads. Correcting one step removes only .000142 and .000269 mm. The nominal online model uses end of prescribed hold and observed data only. It does not receive these diagnostic force traces.

**Disposition remains open.** Timing regression passes. No factor-of-two or thickness bug found. Same k and scalar memory constants do not make a supported network equivalent to a scalar diametral spring. [WB1.4](wb1.4.md) isolated gravity-free prescribed displacement gave first RMS force errors .009320 N using material shortening and .258035 N using envelope closure. Here load asymmetry and support, delayed contact from a wider opening and differences between material and envelope definitions complicate transfer. Flat second had zero bilateral samples and soft only 60/200. These windows do not establish active compression correspondence. A support effect is plausible but confounded by pose and loading. No acceptance threshold, bias fit, variance inflation or sensor calibration. Resolve contact validity and the desired feature definition before scientific inference.

## Independent synthetic numerical checks

V1–V8 passed. These checks establish executable numerical behavior. Exact arrays and assertions are in test_controller.py.

|Fixture and purpose|Inputs|Expected and observed|Acceptance|
|---|---|---|---|
|V1 terminal choice|b=(.6,.4), identity rewards, zero terminal time|(.6,.4), first wins|absolute 10⁻¹⁴|
|V2 informative|V1 plus perfect revelation, .1 s at ρ=1|.9 wins|10⁻¹⁴|
|V3 uninformative|two equal cells for both states, same time|.5 loses to .6|10⁻¹⁴|
|V4 complementarity|uniform four states, .5 safe or identity reward, either bit costs .1|stop .5, forced one .4, two .8, first bit wins ordered tie|independent bit enumeration 10⁻¹⁴|
|V5 cell probabilities|unit variance means 0 and 10⁶, cuts 0,9. Correlation .6, means (.2,.4),(0,0), transformed cuts .3,.1|scalar .5 and survival at 9, sole supported cell for second extreme. First joint mass Φ(.1)Φ(−.225) matches conditional quadrature|tail relative 10⁻¹², joint absolute 10⁻¹², posterior mixture reconstructs (.2,.8)|
|V6 vectorization|2×2 inputs below, one step|exact scores (.0625,−.306192,−.127957,−.024537,.174069), max lookup error .00000607, ranking unchanged|.002 absolute vs exact, 10⁻¹² vs identical tables|
|V7 common price|equal arrivals, choices (reward,time) (.8,1),(.1,3) then (.1,5),(.4,3), h₀=1|first then second, 1.2/6=.2, zero duration rejected|10⁻¹²|
|V8 execution|index zero, depth and budget two|traction then grasp, one remaining, closed, positive memory and exposure, no further probes|exact manual continuous log posterior, distinct from cell beliefs, time .8+hg|

Transport tests reject mismatched sources, altered digest and missing coverage. Fresh interpreter runs all paired cycles with MuJoCo imports forbidden. No classifier, production calibration or performance inference from the mock.

## Paired execution and bounded timing

Use configs/reduced-synthetic.json mechanics and sensing, incoming-synthetic.json tiers and uniform damage marginal, nominal geometry and evaluation seed 505. k=(500,1000), μ=(.3,.6), joint rows (.1,.2),(.3,.4), copula −.6. N=1 N, T=.4 N, hold .2 s, recovery .1 s, two probes available. Cd=.65, h₀=.5 s, hd=.7 s, 256 lookup intervals. Mock grasps 1 and 1.5 N specialize below and above μ=.45 respectively. Match gives success, otherwise failed pickup or drop, with two equally weighted rows detailed in mock.json. Terminal-only solution ρ₀=.125 within 10⁻¹² of (.8−.65)/1.2. Sample throughput uses realized sums.

|Depth|Mean net reward|Mean seconds|Throughput|N/T totals|Outcomes|Mean ms/cycle|
|---|---:|---:|---:|---|---|---:|
|0|.100|1.200|.083333|0/0|32 voluntary|.400|
|1|.625|4.5875|.136240|0/32|32 successful|2.421|
|2|.625|4.5875|.136240|0/32|32 successful|4.187|

Same 32 IDs. Both probing policies used 13 low and 19 high grasps. Other outcomes zero. Damage min, quartiles and max at zero depth (.00559,.15039,.24614,.30245,.39967), gross values .6 ×20 and 1 ×12. At both positive depths (.06671,.20409,.29477,.35317,.45883), values .2 ×6, .6 ×18 and 1 ×8. Raw distributions in depth*.json.

Local Apple silicon, Python 3.12.14, OPENBLAS_NUM_THREADS=1. Median of nine complete root decisions in ms with compiled tables. Columns correspond to depths 0/1/2. Coarse cuts .0024 for N and (.001,.27) for transformed traction. Fine boundaries in policy16.py. Extra probe is N at .75 N. The 5×5 fixture uses equally spaced axes with independent uniform masses and zero copula correlation.

|Grid|Probe count|Bins per axis|0|1|2|
|---|---:|---:|---:|---:|---:|
|2×2|2|2|.048|.754|2.379|
|2×2|2|4|.051|.812|2.326|
|2×2|3|2|.049|1.146|4.183|
|5×5|2|2|.062|1.499|4.289|
|5×5|2|4|.063|1.480|4.299|
|5×5|3|2|.064|2.120|8.391|

Direct per-cell prediction and scalar pricing took 2.598 and 7.745 ms at depth one, respectively 3.4× and 5.2× the optimized time with maximum errors 8.33×10⁻¹⁷ and 5.56×10⁻¹⁶. Refinement changed the 5×5 traction score from .058212 to .079493 against diversion .0625, switching both positive depths. Check decision stability before selecting resolution. Depth two is locally practical at these sizes. At the observed paired mix, 10,000 scenarios across all three policies project to about 70 serial seconds excluding setup and persistence. Timing varies with machine load, action set, branching and hardware. No production recommendation follows.
