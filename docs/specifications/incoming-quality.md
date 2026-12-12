# Incoming quality and residual value • WB1.3b with WB1.5b grading

## Decision record

IC1 through IC5 with IC2-R are researcher-approved as a group. Each arrival has observed geometry (including mass) and pose. K in N/m, dimensionless jaw friction μ and upstream damage D₀ are hidden. K and μ remain fixed within a cycle. Initial internal displacement x, workstation exposure Ln in seconds and Ls in joules are zero. The upstream association does not cause in-cycle stiffness or friction changes. See [damage law](constitutive-mechanics.md). Grasping aims to maximize economic reward rate. Information is instrumental. WB1.5b supersedes the writeoff with grade IV salvage. See [economic accounting](economic-accounting.md) and the [information architecture](information.md).

## Implementation in src/adaptive_grasping/incoming.py

Let πᵢⱼ be joint probability on the existing ordered K,μ axes and pᵢ its row sums. Require each pᵢ positive and total one (absolute tolerance 1e−14). Force remains a separate characterization axis. Select i by inverse discrete CDF using U=Φ(Zk), and j independently within row i with weights πᵢⱼ/pᵢ. Thus P(i,j)=πᵢⱼ and μ ⟂ D₀ given i. For independent standard normal Zk,ε and explicit r∈[−1,0],

    ZD = r Zk + √((1−r)(1+r)) ε
    K = F_K⁻¹(Φ(Zk))
    D₀ = F_D⁻¹(Φ(ZD)).

ZD is standard normal, preserving the marginal. A scaled continuous beta with explicit positive shapes and endpoints 0≤low<high≤1 implements F_D. Uniform uses both shapes one. This family and all numbers in configs/incoming-synthetic.json are implementation fixtures. No population is calibrated.

BankSpec.sample(index) supplies unchanged nuisance draws and ID. Save the entire prior, bank, stream version and index for reproduction because the ID alone identifies only the original scenario. PCG64 streams seeded by SeedSequence(bank.seed, spawn_key=(3, namespace code, stream)) use stream 0 for U, 1 for μ and 2 for Φ(ε). Advance by index, one binary64 uniform per arrival per stream. Replace exact zero with 2⁻⁵⁴. Changing r pairs all draws. Probabilities below RNG resolution can be integrated but cannot be reliably sampled. Arrival.observe returns only geometry, position, quaternion and prior. Keep Arrival, seeds and diagnostics outside policy inputs.

Let aᵢ=Σⱼ<ᵢ pⱼ and bᵢ=aᵢ+pᵢ. Conditional on i, U is uniform in that interval. With h=Φ⁻¹(F_D(z)), σ=√(1−r²),

    Gᵢ(z) = ∫[Φ⁻¹(aᵢ),Φ⁻¹(bᵢ)] φ(t) Φ((h−rt)/σ) dt / pᵢ
          = ∫[0,1] Φ((h−rΦ⁻¹(aᵢ+pᵢs))/σ) ds.

Use nearer-tail quantiles with separately summed upper mass. Adaptive integration includes transition points at (h±9σ)/r and h/r when interior, absolute and relative targets 2e−12, reported error above 1e−9 rejected. At support boundaries return 0 or 1. For r=0 return F_D. For r=−1 clip (F_D(z)−(1−bᵢ))/pᵢ to [0,1].

For 0<d₁<d₂<d₃≤1 and 1>v₂>v₃>v₄>0 the grade multipliers are 1,v₂,v₃,v₄ on successive left-closed tiers. Multiply by W₀>0. With A=βLn+ηLs≥0 and D=1−(1−D₀)exp(−A), D<d iff D₀<1−(1−d)exp(A). Decomposing grades into nested indicators gives

    qₕᵢ = Gᵢ(1−(1−dₕ)exp(A))
    W̄ᵢ = W₀ [v₄+(1−v₂)q₁ᵢ+(v₂−v₃)q₂ᵢ+(v₃−v₄)q₃ᵢ].

For d<1 use −expm1(log1p(−d)+A) only for negative arguments, else threshold zero. At d=1 the threshold stays one for finite A. Tiers.precompute linearly interpolates through the final finite cutoff −log(1−d₃) (use d₂ when d₃=1), constant thereafter. Lookup needs no online sampling or quadrature. This marginalization assumes no additional observation of D₀ conditional on K. Revisit if sensing changes.

## Synthetic verification • tests/test_incoming.py

All G fixtures use seed 505, evaluation namespace, K=(100,200,300), μ=(.2,.4), joint rows (.16,.04),(.15,.15),(.10,.40), uniform [0,.4] unless specified. See verbose test transcript for independent integrals, actual values and assertions.

|Fixture|Expected and observed|
|---|---|
|G1 pass|r=0 at .1,.2,.3 returns .25,.5,.75 every row within 1e−14.|
|G2 pass|100000 draws r=−.6. Frequencies .19872,.30099,.50029 vs .2,.3,.5 ±.006. Mean .199998 vs .2 ±.002. Decile, quartile, median, upper quartile and 90th percentile .040416,.100136,.199554,.300389,.359942. Conditional means .295953,.229630,.144056 decrease. Pearson −.522743, Spearman −.523221. Paired independent draw retains K and μ exactly.|
|G3 pass|Weighted G at 0,.1,.2,.3,.4 reconstructs uniform within 5.1e−16 at −.6 (limit 1e−8). Also tests beta, near singularity and 1e−20 tails.|
|G4 pass|Indices 19,1,19 and fresh 19 agree exactly across A and batch. Original nuisance scenario unchanged. Different namespace differs.|
|G5 pass|Joint rows (.15832,.04040),(.14989,.15110),(.09869,.40160) within .006. Within-row two-sample KS .01443,.00933,.00832 below .04. Independence follows from separate stream construction.|
|G6 pass|Unit W₀ and thresholds .2,.4,.6 give 1,.6,.2,.05,.05 at 0,.2,.4,.6,1 exactly and 1,.6,.2 one float below successive thresholds.|
|G7 pass|At 0 and ln(1.25), independent values .8 and .45 within 1e−14, direct integration within 1e−12.|
|G8 pass|At A=0,.1,ln(1.25),.4,.6,.9 all rows bounded and within 1e−8 of direct payoff integration against P(K given D₀), .012 of empirical means and weighted reconstruction within 1e−8. 128 interval midpoint errors at most .001252,.000233,.002512 vs .01. Monotonicity tolerance 1e−10. Sampled errors only.|
|G9 pass|A=1000 gives .05 exactly (.2 if d₃=1). Invalid inputs raise ValueError.|
|G10 pass|Changing all three hidden values leaves observation exactly equal. Field whitelist in test_g4_g10_boundary.|

## Motivation supplied by researcher

[Wanfen II grasping](https://doi.org/10.1177/1729881417724190), [second grasping study](https://doi.org/10.1016/j.biosystemseng.2018.05.003), [Van Linden et al.](https://doi.org/10.1016/j.postharvbio.2006.07.001), [Al-Dairi et al.](https://doi.org/10.3390/horticulturae7050113) and [Hsiao et al., Task-Driven Tactile Exploration, RSS 2010](https://dspace.mit.edu/entities/publication/8d50fc89-4fdf-4ad9-bc15-ccef9a362566) motivate questions about handling, quality and task value. None is used as quantitative validation of the copula or damage law.
