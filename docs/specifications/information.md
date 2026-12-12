# WB1.5b decision register and information architecture

## Research decisions

|Status|Scope|
|---|---|
|Approved and implemented|Positive grade IV salvage, constant diversion cost, joint empirical reward and time, renewal accounting. [Economic specification](economic-accounting.md).|
|Approved and implemented|Discrete joint mechanical posterior, hidden quality marginalized by stiffness, deterministic conditional memories and exposures, branch-safe transitions.|
|Approved interface|Normal and supported traction probes, terminal grasp and diversion, stochastic observations and times, empirical terminal records, one common time price.|
|Approved objective only|Population renewal optimization with a finite probing budget and positive cycles. No optimizer, baseline policy or horizon selected.|
|Verification only|The [synthetic fixtures and timings](../feasibility/wb1.5b.md) establish numerical behavior on declared inputs. They supply no calibrated physical or economic evidence.|

## What the controller knows

The environment draws one Arrival per cycle. Its K (N/m), jaw friction μ and damage D₀ are private and fixed at arrival. Only damage evolves during processing. The [incoming specification](incoming-quality.md) defines the joint prior, quantile copula and independent addressing. Arrival.observe() returns G (initial semiaxes in m, mass in kg, initial position in m and wxyz quaternion) and the public population model. It excludes scenario addresses, future seeds, true properties, plant memory and exposures. The controller additionally knows commands, processed observations, realized durations and configured model parameters. A sensor adapter is responsible for exposing only approved features. Python callbacks are trusted code, so the type boundary cannot prevent deliberate capture of plant state.

[information.py](../../src/adaptive_grasping/information.py) implements

    s = (G, b, M̂, n)
    b[i,l] = P(K=k_i, μ=μ_l | information)
    M̂[i,l] = (x̂[i,l], L̂n[i,l], L̂s[i,l])
    s₀ = (G, π, 0, N).

At arrival x̂=0 m, L̂n=0 s, L̂s=0 J for every cell. These equalities concern relaxation and workstation exposure only. D₀ remains uncertain. Predictions are deterministic given a hypothesis and supplied history. They carry no separate probability. This is a phenomenological information state. Sufficiency for the full deformable environment has not been established.

The existing Grid validates finite, strictly increasing positive stiffness, nonnegative friction and a separate positive force axis. Full Grid identity is checked conservatively. Only the first two axes index matrices, always in stiffness × friction order. The inherited force axis supplies no action-selection rule. Supply matrices of exact shape, including for one-dimensional information repeated along the other axis. A square array mislabeled by its producer cannot be distinguished from a valid matrix by shape alone. The approved copula Prior needs positive row masses for conditioning and joint normalization within 10⁻¹⁴. Individual zeros are admitted. Belief permits entire zero rows, with absolute normalization tolerance 10⁻¹² and no mass outside prior support in Information.

## Update and propagation

Likelihood(s,a,y,h) returns a Grid and log likelihood matrix for the supplied observation. The duration argument enables use of measured time without specifying its stochastic relation to y. The eventual sensor model must specify the relevant joint or conditional law. For L=log b and λ=log ℓ,

    u = L + λ
    L⁺ = u − log Σ exp(u)
    b⁺ = exp(L⁺).

Shifting finite supported likelihoods and then joint log weights by their maxima preserves odds. NumPy logaddexp reduction computes log-sum-exp. The state stores normalized logs so extremely small terms can regain visible mass later. Exponentiated output can underflow. Zero probabilities or likelihoods use −∞. Reject NaN and +∞. An empty supported intersection raises ImpossibleObservation. No reset, flooring, independence between axes or probe-specific information partition is imposed.

transition(s,a,y,h,likelihood,propagate) uses the same predecessor in both callbacks, rejects an exhausted budget and returns a new state with n−1. Propagation may incorporate a future approved observation correction subject to valid predictions and nondecreasing exposures. No correction is assumed. Matrix inputs are copied to immutable byte buffers. Retrieving probabilities creates a separate array. Successors retain the frozen public arrival, with no raw history, plant instance or simulator import.

Prediction.propagate is one reusable option. Supply per-(k,μ) sequences of (per-finger normal force F in N, duration t in s, abrasion increment in J). Segment times in each cell sum to observed h within 10⁻¹² s absolute. The caller supplies compression-direction diameter d₀ and model parameters. No inference rule mapping a sensor feature to a force history is implied. For each positive hold the existing [Kelvin SLS](constitutive-mechanics.md) satisfies

    F = k max(δ−x,0),    τ dx/dt = γF/k − x
    x(t) = γF/k + (x(0)−γF/k) exp(−t/τ)
    δ(t) = F/k + x(t)
    ΔLn = ∫ (δ(t)/(d₀ ε_ref))^p dt.

KelvinSLS.at_force retains the existing quadrature and constant-strain paths. Zero force calls recover with x⁺=x exp(−t/τ), ΔLn=0. Supplied abrasion increments add independently. No exposure heals. Neither exposure nor damage feeds back to stiffness, friction or shortening. The temporary scalar state’s damage field is discarded. Within one call and stiffness row only, identical x, Ln and ordered (F,t) histories reuse the scalar result. Friction-specific work always accumulates separately. No factorization across stiffness or assumptions of common histories are required.

    Â[i,l] = β L̂n[i,l] + η L̂s[i,l]
    E[W | information] = Σ b[i,l] W̄_i(Â[i,l]).

Each cell is priced before summing. D₀ is integrated out analytically via the conditional CDF. The optional precomputed table avoids conditional integration during online evaluation.

## Decision contracts and normative objective

[decision.py](../../src/adaptive_grasping/decision.py) accepts caller-supplied forces and a Transport(s,Grasp) callable. Evidence is an immutable copy of empirical records indexed by mechanical keys for one force. It carries grid, action, bank identity, physical compatibility identity and synthetic flag. The consumer must match these identities and explicitly opt in to synthetic rows. Evidence is an in-memory interface. A future trusted loader must validate completion, scientific provenance including seeds, physical compatibility, schema and checksums before constructing it. Existing Bernoulli artifacts alone lack the joint rows. No production loader or conditioning set has been established. Keep economic settings outside physical compatibility.

Pricing.divert and Pricing.grasp return mean reward and remaining occupancy, and Payoff.utility applies a supplied common ρ in value/s. Failed pickup has no subsequent choice. At every arrival fixed overhead h₀ is charged once outside the recursion.

    Q_d(s;ρ) = Σ b[i,l] W̄_i(Â[i,l]) − Cd − ρ h_d
    Q_g(s,F;ρ) = Σ b[i,l] E_records[R − ρ h_g | s,k_i,μ_l,F]
    S(s;ρ) = max{ Q_d, max_F Q_g }
    V(ρ,0,s) = S(s;ρ)
    Q_p(s,a;ρ,n) = ∫ [V(ρ,n−1,U(s,a,y,h)) − ρh] K_a(dy,dh | s)
    V(ρ,n,s) = max{ S(s;ρ), max_a Q_p }  for n>0.

The continuation function takes a predictive expectation callback, complete transition and downstream value callable. The predictive callback integrates a supplied function of y,h under the joint kernel. No quadrature or sampler is mandated. The successor already carries n−1 and any incremental degradation. No direct probing revenue or separate damage penalty applies. Immediate termination is available regardless of n. Maxima and the root below are mathematical requirements for later work.

    ρ* = sup_π E_π[R] / E_π[T]
    Ψ(ρ) = sup_π E_π[R−ρT] = E_G[V(ρ,N,s₀(G))] − ρ h₀
    Ψ(ρ*) = 0.

This uses finite-horizon, finite expectation and positive-cycle conditions. One rate prices time across the entire population. Averaging individual ratios solves a different problem. Sweep fixed overhead externally. Exclude computational wall time.

## Open decisions

The researcher retains plant choice and fidelity, probe-induced pose changes, mesh sensitivity of frictional work, abrasion approximation and calibration, and conditioning of transport on prior history. Normal and traction features, likelihoods, noise, production physical and economic values, force grids and durations remain open. The Bellman solution method, maximum horizon, experimental baselines, production bank size and SCC expenditure remain undecided. SCC use requires workload-specific approval under AGENTS.md.

## Literature register

Preserve the [physical and tactile references and their qualifications](incoming-quality.md#motivation-supplied-by-researcher), including the Wanfen II estimation and damage papers, Van Linden et al., Al-Dairi et al. and Hsiao et al. (RSS 2010). Researcher-supplied decision references include Drugowitsch et al., *The Cost of Accumulating Evidence in Perceptual Decision Making* (2012) and Bogacz et al., *Do Humans Produce the Speed–Accuracy Tradeoff That Maximizes Reward Rate?* (2010). These motivate sequential information acquisition and time valuation. None validates the synthetic priors, thresholds or future likelihoods. The proposed research contribution is economic optimal stopping for probing deformable produce. Bayesian estimation and reward-rate mathematics are established tools.

## WB1.6b update

The [physical and numerical decision register](controller.md) supersedes the earlier open solver choice for tentative implementation only. The normative objective and literature qualifications above stand.
