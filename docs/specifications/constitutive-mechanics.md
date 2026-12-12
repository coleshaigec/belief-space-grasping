# Approved WB1.2 constitutive mechanics

This record extends Phase 2 normal loading by interfacial sliding work. The prior normal model is recovered at zero abrasion susceptibility or zero incremental work. All SI quantities refer to one specimen.

|Symbol|Meaning and domain|Unit|
|---|---|---|
|a,b,c and m|Positive ellipsoid semiaxes and mass|m and kg|
|k, μ|Latent positive effective stiffness and nonnegative Coulomb coefficient|N/m and dimensionless|
|d₀|Positive unloaded diameter in the compression direction|m|
|δ|Nominal total whole-specimen closure, positive in compression|m|
|x|Recoverable delayed shortening, nonnegative|m|
|Fₙ|Effective scalar compressive force, equal to each jaw reaction in symmetric compression|N|
|γ, τ|Nonnegative relative creep compliance and positive creep time|dimensionless and s|
|β, p, ε_ref|Nonnegative rate, exponent greater than 1, positive strain scale|s⁻¹, dimensionless, dimensionless|
|η|Known nonnegative abrasion susceptibility, no default research calibration|J⁻¹|
|Lₙ, Lₛ|Cumulative normalized contact exposure and dissipated jaw work|s and J|
|Pₛ|Nonnegative sliding dissipation rate|W|
|D₀, D|Initial and current damage in [0,1]|dimensionless|

## Normal branch

    Fₙ = k max(δ − x, 0)
    τ dx/dt = γ Fₙ/k − x
    δ = Fₙ/k + x                                  for prescribed Fₙ > 0
    ε = δ/d₀                                      during compression
    dLₙ/dt = 1{active compression} (ε/ε_ref)^p

The product is evaluated only on the positive branch. At fixed positive δ the active target is γδ/(1+γ) with time constant τ/(1+γ). For x > δ first propagate freely to t* = τ log(x/δ). Before recontact the force and incremental normal exposure vanish. For δ ≤ 0 there is only free recovery x₂ = x₁ exp(−T/τ). In free recovery x measures residual shortening while the imposed closure remains separate. On active duration A the increment is A(δ/(d₀ ε_ref))^p. For prescribed positive force the target is γFₙ/k and time constant τ. Integrate evolving strain with SciPy quad, internal points τ,8τ,32τ within the hold, epsabs=0 and epsrel=10⁻¹⁰. Constant strain uses a product. A zero-time change may change force or compression without changing x or exposure. Exposures are tracked even when β=0 or D=1.

## Interfacial work

For each jaw–specimen contact c use a common frame, a unit contact normal n, force f acting on the specimen in N, and local velocity v of the specimen material relative to the jaw in m/s. Let Q = I − nnᵀ. Then

    f_t = Q f
    v_rel,t = Q v
    Pₛ = Σ_c max(0, −f_t · v_rel,t)
    Lₛ = ∫ Pₛ dt

Each active pair contribution appears once. The clamp precedes the sum. Positive signed power is separately diagnostic. Support reactions, actuation effort, rigid center motion and normal compression work do not substitute for jaw dissipation. The caller selects contacts and supplies physically corresponding velocities. Under ideal equal Coulomb sliding at constant force and equal sliding distance ℓₛ per side the integral reduces to 2 μ Fₙ ℓₛ. This is a verification or estimator approximation only. Sliding changes neither k nor μ nor the normal state law.

## Single irreversible update

Independent additive hazards act on remaining undamaged fraction R = 1−D. The assumed law dR/dt = −R(β dLₙ/dt + η Pₛ) integrates to

    D = 1 − (1−D₀) exp(−β Lₙ − η Lₛ)
    D₂ = D₁ + (1−D₁) [−expm1(−β ΔLₙ − η ΔLₛ)]

The second expression is the only implemented update. It is accurate at small exposure and avoids evaluating a growing exponential. Both terms in the exponent are dimensionless. At saturation R=0 stays zero. A positive energy E50 gives η=ln(2)/E50 by setting the abrasion-only surviving fraction to 1/2. This phenomenological law excludes static shear damage without slip, spatial tissue failure, rupture, permanent set and feedback from D. Normal loading may still damage a sticking specimen.

## State and configuration contract

In src/adaptive_grasping/mechanics.py, WorkpieceState is frozen. x, current damage, normal_exposure and abrasion_exposure default to zero. A checkpoint stores current D and cumulative counters. No independently propagated D₀ or second damage is stored. Direct checkpoint construction is for trusted current values, with scalar domains validated. Counters alone cannot determine current damage without the original D₀ and coefficient history. Start a new history with WorkpieceState(x,D₀), then call advance_exposure once with any initial Lₙ and Lₛ. For example .2 initial damage, .4 s and .003 J at β=.5 and η=100 yield .5147754722298932. Do not reapply prior increments when restoring the resulting checkpoint.

KelvinSLS.at_force and at_compression advance normal exposure. Pass their returned state to advance_exposure with abrasion only when the same interval also incurred sliding. Alternatively provide both increments together for externally prescribed histories. Do not count a hold twice. recover preserves both counters and D. Carry the returned state across actions with elapsed-time recovery only. A fully unloaded, separated interval has no contact work.

In scientific_config.py raw initial_state.damage is D₀ before any configured initial exposures. Raw extended inputs may also specify normal_exposure and abrasion_exposure. A second current_damage field is rejected. Resolved state in the manifest records the resulting checkpoint, not raw input for initialization. Older inputs omitting constitutive.eta retain η=0 and accept only x and damage. Explicit eta (including zero) selects the extended model. scientific_smoke.py binds the model label, all coefficients and resolved state into physical compatibility. Old stored identities are not silently rewritten. The schema 2 integrity gates remain required with caller-supplied expected identity. Smoke output is synthetic regardless of coefficients.

## Integration boundary

The scalar equations remain approved independently of simulator elasticity. Physical force and local motion are authoritative for the eventual plant. The mapping from a deforming geometry to d₀, δ, active compression and effective force remains a research decision. No equivalence between the flex trial and this law is established. See [WB1.2 feasibility](../feasibility/wb1.2.md).
