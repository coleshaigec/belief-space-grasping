# Renewal accounting decision record • WB1.5b

The researcher superseded WB1.4b’s zero-value writeoff. A dropped tomato is fully damaged for this handling objective and retains the lowest commercial value. Alternative processing motivates this convention. It implies nothing about food safety. No production schedule or processing cost is calibrated.

## Grading and analytical conditioning

[incoming.py](../../src/adaptive_grasping/incoming.py) implements the [incoming model](incoming-quality.md). For finite W₀>0, 0<d₁<d₂<d₃≤1 and 1>v₂>v₃>v₄>0,

    W(D)/W₀ = 1    on [0,d₁)
              v₂   on [d₁,d₂)
              v₃   on [d₂,d₃)
              v₄   on [d₃,1].

Equality always enters the lower bracket. The nested-indicator decomposition is v₄ + (1−v₂)1{D<d₁} + (v₂−v₃)1{D<d₂} + (v₃−v₄)1{D<d₃}. For ordinary handling A=βLn+ηLs is dimensionless. Solving D=1−(1−D₀)exp(−A)<d for D₀ gives

    q_hi(A) = G_i(1 − (1−d_h)exp(A)),    G_i(z) = P(D₀ < z | K=k_i)
    W̄_i(A) = W₀ [v₄ + (1−v₂)q_1i + (v₂−v₃)q_2i + (v₃−v₄)q_3i].

The conditional distribution integrates over the stiffness quantile bin under the approved Gaussian copula. Given stiffness, neither friction nor the supplied observations and terminal records provide additional information about D₀ in this formulation. This assumption needs review if sensing or damage feedback changes.

For d<1 form u=log1p(−d)+A. Return a zero CDF argument for u≥0 and −expm1(u) otherwise. All finite grade crossings end by −log(1−d₃) when d₃<1 and W̄ then equals W₀v₄. The requested d₃=1 boundary has a different continuous-population limit. The last argument remains one, so any finite ordinary A beyond the d₂ cutoff gives W₀v₃. Exact D=1, including a drop, still gives W₀v₄. When finite increases from D<1 round to one, realized scalar accounting uses the preceding float to preserve this distinction. If the caller already supplies D=1 the prior condition cannot be reconstructed.

Tiers.precompute uses linear interpolation through the last finite cutoff and constant extension. ValueTable binds the interpolants to their prior, grade schedule and interval count. Pricing can use either conditional integration or a supplied table. Table error is resolution dependent.

## Realization and expectation

[economics.py](../../src/adaptive_grasping/economics.py) separates environment accounting from prediction. A Terminal contains outcome Z, incremental normal seconds ΔLn, incremental abrasion joules ΔLs and remaining workstation duration h. For realization supply the current condition before the increments. The final quality contains cumulative actual exposures even on a drop. Ordinary damage advances once from the current damage. The drop branch sets damage to one directly.

|Outcome|Gross|Direct cost|Net|
|---|---|---|---|
|SUCCESS, delivery|W(D_final)|0|W(D_final)|
|DIVERT, voluntary|W(D_current)|Cd|W(D_current)−Cd|
|FAILED, pickup without a drop|W(D_final)|Cd|W(D_final)−Cd|
|DROP|W₀v₄|0|W₀v₄|

Cd≥0 is an incremental alternative-processing cost. Net diversion can be negative. A voluntary diversion has no further exposures. Failed pickup commits immediately to forced diversion. Its duration includes remaining station occupancy. No retry, diversion multiplier, probe fee, grasp fee or drop recovery fee applies. Numerical exceptions and incomplete simulations never produce an economic outcome.

Use realize for physical records. Cycle also supports prevalued positive gross inputs for non-drop accounting. Drops require validated full-damage final quality and tiers. divert_all consumes current gross values (including positive grade IV) and applies Cd once per arrival.

For each positive posterior mass bᵢⱼ, supply rows r=1,…,mᵢⱼ for a single action. Row exposure Aᵢⱼᵣ=Âᵢⱼ+βΔLnᵢⱼᵣ+ηΔLsᵢⱼᵣ. Set Vᵢⱼᵣ=W₀v₄ directly for drops, otherwise W̄ᵢ(Aᵢⱼᵣ). Then

    E[R] = Σᵢⱼ bᵢⱼ Σᵣ (Vᵢⱼᵣ − Cd 1{FAILED or DIVERT}) / mᵢⱼ
    E[h] = Σᵢⱼ bᵢⱼ Σᵣ hᵢⱼᵣ / mᵢⱼ.

Uniform empirical weights apply within each hypothesis. Preserve joint rows even when sample counts differ. Neither mean damage nor independent marginals determine this payoff. The known_initial test hook bypasses the CDF for deterministic fixtures only. The decision API always uses the population prior.

## Cycle accounting and regression

The renewal point is start of processing one arrival. Physical T=h₀+Σ h_probe+h_terminal>0 in seconds. Finite nonnegative components include release, workstation return and any occupied recovery time, excluding off-station processing, queue delay and simulator runtime. Enter fixed overhead once, with h₀ supplied per experimental setting. Summary.rate=ΣR/ΣT. See [normative optimization](information.md).

Tests E-T1 and E-T2 now use .05 as grade IV gross, −.10 after Cd=.15 and .05 on drop. In E-T5 the paired mean of a grade I delivery and either grade IV or drop rises from .5 to .525. The mixed-belief case gains .375×.05. Earlier G6, G8, G9 fixtures now include positive salvage in direct grading, integration, Monte Carlo, interpolation and saturation. No change to copula sampling, renewal timing, analytical tolerances or physical mechanics. See [verification](../feasibility/wb1.5b.md).
