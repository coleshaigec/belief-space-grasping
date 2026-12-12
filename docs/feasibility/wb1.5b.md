# WB1.5b | local verification ledger

All cases passed. All inputs are synthetic. See [information decisions](../specifications/information.md), [economics](../specifications/economic-accounting.md) and [mechanics](../specifications/constitutive-mechanics.md). The archive includes full-precision expected and observed arrays, maximum absolute errors, exception checks and pytest results in outputs/wb15b/fixtures.txt. [test_information.py](../../tests/test_information.py) gives executable inputs and independent references. [test_incoming.py](../../tests/test_incoming.py) supplies G7/G8 for E8.3/E8.4. [test_economics.py](../../tests/test_economics.py) retains the earlier regression cases.

The tables show expected and observed values together to displayed precision unless separated. Errors are maximum absolute differences, rounded up where abbreviated. Unless stated otherwise absolute tolerance is 10⁻¹⁴ with zero relative tolerance. Exact gates include exception types, zero support, keys and action availability. Every rejection below produced the expected exception. Numerical error is inapplicable to these categorical checks.

## Economics

E8 uses W₀=1, d=(.2,.4,.6), v=(1,.6,.2,.05), Cd=.15. The implementation locations are incoming.Tiers, economics.realize, expected_terminal, divert_all and summarize.

|Case|Input and purpose|Expected and observed|Error / limit|
|---|---|---|---|
|E8.1|0, each threshold with its two adjacent floats, 1. Protect equality semantics.|1, (1,.6,.6), (.6,.2,.2), (.2,.05,.05), .05|0 exact|
|E8.2|D=.2 delivery, voluntary and failed, D=.6 delivery and diversion, drop at D=0. All increments zero, h=1. Isolate fees and salvage.|.60,.45,.45,.05,−.10,.05. Drop final D=1.|≤5.56e−17|
|E8.2 diagnostics|Drop from x=.001, D=.2, Ln=.3, Ls=.004 with increments .2,.001. Prevent fictitious exposure.|R=.05, D=1, Ln=.5, Ls=.005. Grade IV baseline at h₀=.2,h=.8 gives −.10/s.|0 for drop, ≤1.39e−17 for baseline|
|E8.3|Independent uniform [0,.4], A=0, ln(1.25),1000. Integrate the actual step payoff independently on the first two.|q=(.5,1,1),(0,.625,1). Values .8,.45,.05. At d₃=1 ordinary A=1000 gives .2, exact D=1 gives .05.|q and formula ≤1.12e−16, integration ≤2.23e−16 / 1e−12|
|E8.4|Correlated population below. Protect dependence, bounds and marginalization.|18 conditional checks and six marginal checks passed. At A=0 means (.664224963,.753961515,.881933106), weighted .8.|Quadrature ≤2.10e−14 / 1e−8, MC ≤.000899 / .012, marginal ≤1.78e−15 / 1e−8|
|E8.5|D₀=0, β=1, η=10, zero work. Equal success, failed, drop with ΔLn=−ln(.7),−ln(.5),0 and h=1,2,3. Check record-wise aggregation.|(.60,.05,.05), mean .70/3 and 2 s. Same through expected_terminal with known initial and with uniform [.01,.02].|≤2.78e−17|
|E8.6|Complete cycles (.8,2),(.4,4). Protect renewal ratio.|.2 vs observed .20000000000000004. Mean of rates .25 excluded.|2.78e−17|

E8.4 uses configs/incoming-synthetic.json, seed 505, 100000 evaluation draws, r=−.6, K=(100,200,300), μ=(.2,.4), joint rows (.16,.04),(.15,.15),(.10,.40), uniform [0,.4]. At A=0,.1,ln(1.25),.4,.6,.9 the reference integrates W(D) against P(K bin | latent damage quantile) divided by bin mass. The second reference directly grades simulated damage. All values in [.05,1]. Exact samples at 128 interval midpoints per stiffness were nonincreasing within 1e−10. Maximum interpolation errors .001251035,.000232819,.002511827 below .01. No uniform error bound asserted. G1–G5 and G10 retain the population and observation checks.

## Information

Location information.Belief, Information.initial and transition. Unless overridden the two-axis fixture uses K=(500,1000), μ=(.2,.4), force metadata (1), π=((.1,.2),(.3,.4)), independent uniform [0,.4]. B1–B6 use K=(1,2,3), μ=(.2), π=(.2,.3,.5) as a column. Likelihoods are supplied as logs.

|Case|Input and purpose|Expected and observed|Error|
|---|---|---|---|
|B0|Arrival described below, budget 3. Replace hidden k,μ,x,D,Ln,Ls by 999,.99,.01,.9,.2,.3. Protect privacy.|Identical observable inputs and prior, three zero arrays, n=3. Arrival itself rejected.|≤1.39e−17, zero arrays exact|
|B0.1|μ=(.2,.4,.6), π=((.1,.2,.1),(.15,.25,.2)). Protect axis order.|Same 2×3 probabilities, sum 1, exact key order. Transpose and K=(500,999) mismatch rejected.|≤1.39e−17|
|B0.2|Branch from identical root with the two actions below. Protect siblings.|Root Ln=0, first B8, sibling B7. No shared memory. Write and write-enable rejected.|≤5.56e−17|
|B1|ℓ=(.5,.2,.1). Direct product and normalization.|(10,6,5)/21|≤2.78e−17|
|B2|ℓ=(.4,.4,.4). No information.|(.2,.3,.5)|0|
|B3|B1 then (.2,.8,.4) or elementwise product. Sequential consistency.|(.020,.048,.020) normalized to (5,12,5)/22|≤2.78e−17|
|B4|λ=(−1000,−1001,−1002). Avoid underflow.|π times (1,exp(−1),exp(−2)) normalized, (.529056477,.291943502,.179000021)|≤5.56e−17|
|B5|π=(.6,0,.4), ℓ=(.2,100,.8). Preserve support.|(3,0,8)/11|0|
|B6|All zero likelihood or only unsupported mass. Reject impossible evidence.|ImpossibleObservation. Partial (1,0,0) gives exact (1,0,0).|exact|
|B7|ℓ=((.8,.4),(.2,.6)). Check joint update.|((4,4),(3,12))/23. Marginals (8,15)/23 and (7,16)/23.|≤1.12e−16|
|B8|ℓ=((.8,.8),(.2,.2)). Preserve conditional friction.|((4,8),(3,4))/19. Conditional rows (1,2)/3,(3,4)/7.|≤1.12e−16|
|B9|Zero, all ones, ((1,−1),(1,0)), NaN or infinite prior. Empty K, log arrays NaN,+∞,(2,) or (1,2).|ValueError for each invalid input.|exact|

Friction-only likelihood ((.8,.2),(.8,.2)) gives ((2,1),(6,2))/11. Sequential log changes (0,−1000,0) and (0,1000,0) restore the original masses to 2.28e−14 within 1e−12 even though an intermediate probability underflows.

## Mechanical predictions and valuation

Location information.Prediction, Segment, transition and decision.Pricing. Fixture d₀=.05 m is a supplied synthetic model input, independent of the sampled ellipsoid. γ=1, τ=.2 s, p=2, ε_ref=.1, β=1/s, η=10/J. Each hold lasts .2 s. The independent reference uses r=exp(−1), x⁺=F/k+(x−F/k)r. During a loaded hold set a=2F/k, b=x−F/k. Then ΔLn=.2[a²+2ab(1−r)+b²(1−r²)/2]/.005² by integrating the squared strain. Recovery contributes zero.

|Case|Input and purpose|Expected and observed|Error / limit|
|---|---|---|---|
|M1|1 N from rest. Resolve stiffness.|x=(.001264241117657,.000632120558829) m, δ=(.003264241117657,.001632120558829) m. Ln=(.060923203938159,.015230800984540) s.|x,δ ≤4.43e−16 / 1e−15, Ln ≤6.94e−18|
|M2|Free from (.002,.3,.004). No healing.|(.002/e,.3,.004)|0|
|M3|Forces (1,0,.5), work (.001,0,.002). Check continuous versus three updates.|x=(.000803216989,.000401608494), Ln=(.083092714237,.020773178559), Ls=.003 in both columns.|≤1.39e−17|
|M4|Start after M1 with .001 J, repeat 1 N adding (.001,.002) J by μ. Test one-way coupling.|Ls=(.002,.003) each row, predecessor unchanged, x equal across μ.|0|
|M5|Same π, A=0 versus ln(1.25). Price history.|.8,.45|≤5.56e−17|
|M6|Diagonal masses (.5,.5), A rows 0 and ln(1.25). Check nonlinear averaging.|.625, differs from grading mean exposure by >.001.|0|
|M7|−1, NaN, +∞ in F,t,work,Ln or h, wrong μ, missing keys, short array, .2 s history for .1 s action.|ValueError. Decreasing exposure also rejected.|exact|

Reuse comparison uses μ=.1,.2,.3,.4,.5 at both stiffnesses. x=(.001,.001,.002,.001,.001), Ln=(.3,.3,.3,.4,.3), Ls=(.001,.002,.003,.004,.005). Load 1 N except .5 N at μ=.5 for .1 s with work μ/100, recover .1 s. All ten cells matched uncached scalar calls starting at D=.7 exactly.

## Integrated sequence and import boundary

tests/test_information.py::test_sequence and experiments/verify_information.py use scenario-smoke.json population, evaluation seed 505, count 3, index 0. The hidden synthetic draw has K=1000, μ=.2 and D₀=.31584768859157436. Only observe() reaches initialization. Start n=2. Predetermined normal 1 N with B8 likelihood then traction .5 N with B7 likelihood. Each supplied segment lasts .2 s with work .001 or .002 J according to the friction column. Both steps use the same predecessor for estimation and loading. No action is optimized.

The first posterior is B8. The second is ((16,16),(3,12))/47, maximum error 5.56e−17. Budget 2→1→0. First memory and normal exposure match M1. Final x=(.001097208875,.000548604437) m, Ln=(.098509730925,.024627432731) s by row. Ls=(.002,.004) J by column. All match the independent integral within 1e−14. A third probe is rejected.

For an independent payoff reference, intersect inverse-transformed grade intervals with [0,.4], weight lengths by grade values and divide by .4 to obtain f(A). The joint 1 N synthetic grasp records (Z,ΔLn,ΔLs,h) are (SUCCESS,.1,0,1), (FAILED,0,.01,2), (DROP,0,0,3) at each hypothesis. Use the final posterior to average f(A)−.15 for diversion and [2f(A+.1)−.15+.05]/3 for grasp. Expected and observed rewards .491290287785273 and .288420528937544. At ρ=.1 and h_d=.4, utilities .451290287785273 and .088420528937544. Mean grasp terminal time 2 s. With h₀=.5 and two probes, expected T=2.9 s and grasp R−ρT=−.00157947106245626. Maximum absolute discrepancy 4.45e−16 within 1e−14. The 256-interval lookup differed by ≤1.36e−6 within 1e−4. Wrong populations, unapproved synthetic evidence, bank mismatches and voluntary grasp rows rejected.

An independent callback exercise uses successor value b⁺[0,0] and supplied pairs (y,h)=(1,.1),(2,.3) weighted .25,.75, likelihood rows (1,y) at the first posterior. Expected .25(4/19−.01)+.75(4/31−.03)=.12440577249575552, observed .12440577249575555, error 2.78e−17. This tests callback plumbing only. A fresh interpreter installed the MuJoCo import blocker before generating an arrival and executing integration and terminal checks. No import attempt and no module present, exact pass.

## Component timing

Mac arm64, macOS 26.5, Python 3.12.14, NumPy 2.5.5, SciPy 1.18.1. Median microseconds per call across nine timed batches after warmup. Repetitions per batch 100,5,20,5 in column order. Memory is the four float64 array payloads only.

|Grid|Bayes|Mechanical|Residual|Transition|Bytes|
|---|---:|---:|---:|---:|---:|
|5×5|26.025|273.575|50.573|314.150|800|
|10×10|35.455|621.883|179.725|677.217|3200|
|20×20|83.056|2076.733|1011.585|2379.700|12800|

experiments/information_benchmark.py uses evenly spaced stiffness 500–1000, friction .2–.6, uniform joint weights, row-major likelihood .1–.9, one shared 1 N hold for .2 s with .002μ J, and 128-interval tables built outside timing. This measures already supplied likelihoods and histories. Each operation visits the grid. State payload scales linearly with cell count. Equal normal histories reduce quadrature to once per stiffness in this fixture. Before reuse the 20×20 transition took 16318 µs. Fully distinct histories may require one integration per cell. No full-cycle, solver or remote throughput inference follows.
