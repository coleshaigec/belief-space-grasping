# WB1.6a | processed observations and regenerative stochastic plant

## Decision register

* Retain the [WB1.4 generalized bond plant](../feasibility/wb1.4.md), independent jaw and support friction, Cartesian reference trajectory and [scalar unilateral Kelvin SLS](constitutive-mechanics.md). Add passive pickup supports as a configurable feasibility option. [Physical results and domain](../feasibility/wb1.6a.md).
* Use an inexpensive separate stochastic model for decision development. [reduced.py](../../src/adaptive_grasping/reduced.py) imports no simulator. [Information states](information.md), [population](incoming-quality.md), the four-tier [economics](economic-accounting.md) and the normative population reward-rate problem are unchanged.
* Processed compression and supported traction reaction are candidate observations. Correlated additive Gaussian error is provisionally approved. Force profiles, noise, geometry conversion, slip, timing and terminal records here are synthetic implementations. No production parameter, solver or physical distribution has been selected.
* The research question concerns economic stopping of mechanical information acquisition. Retain the [literature qualifications](information.md#literature-register). The references motivate the problem. They do not calibrate the cradle, likelihood, biological damage or reduced transport kernel.

## Authoritative states and permitted observations

The numerical reference plant carries all nodal positions, velocities, signed edge memories, robot state and applied control history needed by the feedback law. Its deformation field is free. At a probe boundary, global translation, rotation, contact loading, residual motion, strains and edge memories may still differ. A scalar fit does not identify these fields.

In the reduced environment one Station processes one independent arrival. The runner retains the sampled k, μ, geometry, mass, initial pose and D₀, the current WorkpieceState (x,D,Ln,Ls), timing ledger, budget, random stream address and commitment flag. An arrival begins with relaxed x and zero induced exposure, retaining hidden D₀. The copula and fixed mechanical parameters do not change during a cycle. Only Station.observe() and the returned Reading(features, seconds) enter the controller together with the known action and public model. Never hand the station, random generators, material state, terminal kernel or realized diagnostic Cycle to an in-cycle policy.

The controller carries Information with the observable arrival, log joint posterior, per-hypothesis predicted x, Ln and Ls and remaining budget. It integrates initial quality by the stiffness-conditioned CDF. Neither simulator bond memory nor the realized reduced state corrects these predictions. The same Model can generate and evaluate sensor data. An independently supplied controller Model can deliberately differ. Caller-supplied callbacks and code are trusted. The interface is a scientific data boundary, not process isolation.

## Reduced probe mechanics and work

The explicit synthetic protocol consists of a constant positive per-jaw force F for h seconds, then unloaded recovery for r seconds. Diameter d₀=2b assumes alignment with the initial y semiaxis. This approximation requires reconsideration for rotated or disturbed objects. At the end of active loading the existing KelvinSLS gives

    x_h = γF/k + (x−γF/k) exp(−h/τ)
    δ_h = F/k + x_h
    ΔLn = ∫₀ʰ (δ(t)/(d₀ ε_ref))^p dt,     x⁺ = x_h exp(−r/τ).

The model uses at_force and recover on the plant, and the existing Prediction.propagate with supplied loaded and free segments on the controller. Work uses relative tangential path length in m, never the robot's path length. During assumed sliding,

    ΔLs = Σ_j ∫ μ N_j(t) ‖v_rel,tan,j(t)‖ dt
         = μ (N_L s_L + N_R s_R)   for constant loads
         = 2 μ F s                   for equal loads and common slip.

Sum sliding_work over piecewise constant intervals. Zero load or ideal sticking contributes zero. No work is added during free recovery. The synthetic normal fixture sticks. The traction fixture supplies cumulative relative sliding distance explicitly and assumes supported sliding at feature acquisition. The plant and predictor call symmetric_sliding_work. Actual jaw displacement is a separate diagnostic. Supplied abrasion and normal increments enter advance_exposure with dimensionless hazard βΔLn+ηΔLs. No feedback to k or μ. No cradle damage term.

## Gaussian measurement and estimation

The sensor samples an active-hold feature before recovery and returns it after the action. Within this provisional model the means in SI units are

    m_N = (δ_h) in m
    m_T = (δ_h, 2 μ F) in (m,N)
    y = m + L ε,    ε ~ N(0,I),   L Lᵀ = Σ
    log ℓ = −d log(2π)/2 − Σ_j log L_jj − ‖L⁻¹(y−m)‖²/2.

Gaussian rejects nonfinite, asymmetric, singular or indefinite covariance, and checks feature dimensions. The covariance units are m², m N and N². Positive tangential force here is upward on the workpiece. The Gaussian has unbounded support, with no clipping. Independent noise draws per ordinal are a verification choice. The nominal fixed-duration model rejects incompatible durations. Model.predict returns the whole feature tensor and recovered Prediction. Model.update calls the existing log-domain transition once, decrementing the budget. Both features affect the joint likelihood. The physical window diagnostics in WB1.6a compare predictions under measured loads and do not estimate sensor variances.

## Renewal and randomness

Use the synthetic evaluation BankSpec and index to draw the existing scenario and incoming mechanics. The synthetic runner addresses NumPy default_rng via SeedSequence(bank.seed, spawn_key=(4, namespace_code, index, stream, ordinal)). Stream zero is probe noise, ordinal starts at zero. Stream one with ordinal zero samples the terminal kernel, independent of probe count. Different array or policy evaluation orders leave addresses unchanged. For reproduction retain bank metadata, the incoming joint and damage model, protocol, seed, index, NumPy version and kernel identity. Synthetic flags and namespace checks prevent production banks entering this demonstration.

Probe actions consume their actual h+r. Voluntary diversion can occur at any open decision boundary. Grasp closes the cycle before calling the injected conditional sampler with k, μ, selected Grasp, x, geometry including mass and an independent RNG. The fixture samples one entire row uniformly. Only delivery, failed pickup followed by forced diversion, or drop is allowed through this kernel. A raised exception produces no Cycle and permits no discretionary retry. The sampler contract is provisional. Durations include any remaining station occupancy. A complete Cycle contains the authoritative terminal quality, including both total exposures. Station.state is the last preterminal mechanical condition because a terminal row contains no post-release x. Fresh arrivals require a new Station.

    T = h₀ + Σ(h+r) + h_terminal
    R = W(D_final) − Cd·1{voluntary or forced diversion}.

realize handles the drop override D_final=1 and positive salvage, retaining measured diagnostic exposures. No physical outcome is inferred from numerical failures. The independent choice of actions is external to this API. No optimization or continuation discretization is implemented.

## Synthetic verification

[reduced-synthetic.json](../../configs/reduced-synthetic.json), incoming-synthetic.json and scenario-smoke.json supply exact inputs. Seed 505, evaluation index zero, k grid (500,1000), μ grid (.3,.6), joint ((.1,.2),(.3,.4)), r_copula=−.6. γ=1, τ=.2 s, p=2, ε_ref=.1, β=1/s, η=10/J. N=1 N then T=.4 N, h=.2 s and r=.1 s each. Relative slips 0 and .005 m. σ_N=.0002 m. Traction Σ=((4e−8,2e−6),(2e−6,.0004)), correlation .5. The two-action fixture supplies budget 2. Synthetic grasp 1.5 N, overhead .5 s and Cd=.15. These values serve only the local checks.

The complete numerical input/output transcript is in outputs/wb16/evidence/focused.txt. [Tests](../../tests/test_reduced.py) print expected, observed, maximum absolute error and tolerance. The independent p=2 exposure integral for each active interval is h a²+2τab(1−e^(−h/τ))+τ b²(1−e^(−2h/τ))/2 divided by (d₀ ε_ref)² with a=2F/k and b=x−F/k.

|Fixture and rationale|Expected and observed|Absolute error / limit|
|---|---|---|
|A1–A4, units and one-way coupling|μ=.3,F=.4,s=.005 gives .0012 J. Zero load, stick and recovery give 0. Partition (.002,.001,.002) gives .0012. Doubling μ or F gives .0024. Both k rows (.0012,.0024). Unequal (.2,.4) N with (.001,.003) m gives .00042.|≤1e−18 / 1e−14, zeros exact|
|O1, retained shortening|From rest δ=(.003264241118,.001632120559) m. On repeating N add x/e after prior recovery.|0 vs SLS, memory ≤2.72e−19 / 1e−14|
|O2, dual feature|After N, T means (.001587787,.000793893) m by row and (.24,.48) N by column.|≤2.17e−19 / 1e−14|
|O3, density normalization|At first predicted mean plus 1e−5 in each coordinate compare all cells to SciPy multivariate_normal and posterior to direct arithmetic. Identical N columns exact. Invalid matrices, readings and timing rejected.|log ≤1.14e−13 / 1e−10, posterior ≤1.12e−16 / 1e−12|
|O4, generation|Seed 1616, 10000 draws per protocol from rest. Means (.00162932) and (.00065215,.23997435) vs (.00163212) and (.00065285,.24). True-cell predictive means exact.|max mean error in σ units .01401 / .05. Max covariance error scaled by σᵢσⱼ .01815 / .08|
|R1, pairing|Order 0,1,2 vs 2,0,1 preserves three distinct identities, readings, posterior and outcomes.|exact|
|R2–R3, persistence and boundary|Second x=.000238908415 m, Ln=.01764085194 s, Ls=.0012 J. With success increments .1 s and .001 J, D=.3481374744, T=2.1 s. Public field whitelist and budget gates pass.|≤1.12e−16 / 1e−14, fields exact|
|R4, process accounting|Fresh index zero, rows in config. (R,T)=(.6,1.5),(.45,2.5),(.05,3.5), voluntary (.45,.9). Drop D=1. Invalid rows, exceptions and repeat commitment rejected.|≤5.56e−17 / 1e−14|
|R5, independence|Fresh interpreter forbids MuJoCo before imports and executes a complete cycle twice.|exact pass|

R6 on local Mac arm64, Python 3.12.14. Nine batches of 40 after warmup. Medians in µs for two physical holds plus recovery 72.757, two noise draws including RNG creation 45.727, two information updates 477.444, joint terminal sample 17.826, accounting 7.701, complete predetermined cycle 1134.581. Components are independently timed microbenchmarks, so they need not sum. Full cycle includes arrival generation, initialization, stream addressing and record assembly. No solver or physical reference simulation is timed here.

## WB1.6b update

See [controller and evidence contract](controller.md) for the nominal domain, revised timing diagnostic and evidence checks now required when using a non-synthetic evaluation bank.

## WB1.7a timing and geometry

Protocol now represents unloaded approach a, active hold h and unloaded recovery r, all seconds. A zero default approach preserves historic synthetic presets. For a known starting memory x, first recover to x₁=x exp(−a/τ). Under constant prescribed force F per jaw, sample δ=F/k+x₂ with x₂=γF/k+(x₁−γF/k)exp(−h/τ). End with x₃=x₂ exp(−r/τ). Charge a+h+r once. Only the loaded segment integrates normal strain and receives the prescribed relative sliding increment. Both the actual reduced plant and conditional predictions use existing scalar propagation. The observed unloaded diameter 2b varies by arrival. It is the initial material axis, an approximation to the instantaneous projected width for yawed or rolling bodies. The physical reference uses the current opposite material-pole distance relative to 2b and scales its strain denominator with 0.1(2b). [Physical timings](../feasibility/wb1.7a.md) distinguish actual bilateral duration from this rectangular surrogate.
