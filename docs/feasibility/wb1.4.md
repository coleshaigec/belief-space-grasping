# WB1.4a • bounded physical qualification

**Disposition B.** Scientifically promising, computationally prohibitive for direct large-scale characterization on the measured reference setup. This is an engineering recommendation about the present implementation. The owner has set no cost ceiling. An additional independent obstacle is the lack of mesh convergence in abrasion. Retain for bounded diagnostic work. No production physical qualification, parameter selection or new characterization axis. The approved unilateral scalar [Kelvin SLS](../specifications/constitutive-mechanics.md) remains the decision model. The experiment introduces no rigid replacement, prescribed material coordinates or in-cycle resets.

## M1–M3 • internal law and conservation, pass

src/adaptive_grasping/bonds.py, experiments/volumetric/memory.py and tests/test_bonds.py. For ordered endpoints a,b let n point from a to b, s=|r_b−r_a|−L₀ (m) and ṡ=n·(v_b−v_a). The extension memory bₑ is signed. The synthetic central bond pulls a by fn and b by −fn.

    U = kₑ [(s−bₑ)² + bₑ²/γ] / 2       J
    f = kₑ(s−bₑ) + cₑ ṡ                 N
    τ dbₑ/dt = γ(s−bₑ)−bₑ
    b* = γs/(1+γ)
    Δbₑ = (b*−bₑ)[−expm1(−(1+γ)Δt/τ)]

Force uses pre-step state. The update is exact for frozen extension. Differentiation gives dU/dt = f ṡ − cₑṡ² − kₑ[γ(s−bₑ)−bₑ]²/(γτ). At γ=0 set bₑ=0, U=kₑs²/2. kₑ has units N/m, cₑ N s/m, τ seconds. No native elasticity or edge stiffness is superposed. Python supplies internal nodal forces via qfrc_applied. The model compiler warns about missing native passive forces before this application. Native contact remains external.

* M1. kₑ=1000, s=.002, bₑ(0)=0, γ=1, τ=.2, cₑ=0, dt=.001 s. Expected b=.001(1−exp(−10t)), f=1+exp(−10t). At .1 and .2 s observed (.000632120558828558,1.367879441171442) and (.000864664716763388,1.135335283236612), errors below 1e−14 m and 1e−12 N throughout.
* M2. Nonincreasing fixed-extension U. Maximum centered derivative discrepancy 1.55e−12 W for γ=1, 6.32e−12 W across .3,1,2 vs 2e−10. Reducing the finite-difference half-width from 10 to 1 μs resolved truncation error at γ=2 while retaining tolerance. Free specimen, zero gravity, no constraints on the material. All valid reference runs below 1.12e−15 N net internal force and 5.18e−17 Nm moment vs 1e−12 N and 1e−13 Nm. No positive stored plus nodal kinetic energy increments in final .5 s (1e−12 J tolerance). CSV separates U, nodal kinetic energy, jaw reaction power and nodal constraint power. For force control, integrated axial jaw input .004482 J and material contact work .004183 J. For prescribed repeated closure, .000855 and .001334 J respectively. The latter excess requires caution. These discrete estimates exclude servo work, jaw inertia, tangential carriage work and contact storage. No closed external energy balance established. See logs/audit-final.txt.
* M3. γ=0, cₑ=0, same extension. bₑ=0 and f=2 exactly for all 201 samples.

## M4 • matched history, pass for replay, partial physical correspondence

memory.test and matched.compare. Ellipsoid semiaxes 30/25/20 mm and nominal 62.831853 g. Isolated comparison retains WB1.3 equal-node masses, common μ=.4, gravity off, jaw damping 3, z=.05. Free 27-vertex/48-tetrahedron specimen with 98 bonds. dt=.25 ms. Set γ=1, τ=.2 s, cₑ=.25 N s/m independently of memory. Opposed prescribed jaws close 2 mm from the 51 mm collision envelope over 50 ms with cubic 3u²−2u³, hold through .70 s, then open to 62 mm by .80 s. Repeat from .90 s after reapproach. Force variant removes jaw actuators, applies 2 N inward each with same ramp, then 1 N outward for 40 ms from .70 s. No direct material actuation beyond internal forces.

Scalar at_compression agrees with M1 within 1e−12 N. Each scalar trajectory starts relaxed and continues through release. Use the pre-step force at each sample and propagate over the following measured interval. Inputs are positive material pole shortening or positive 51 mm minus gap during bilateral load. Otherwise allow free recovery. Third replay uses positive measured mean F=(left y reaction−right y reaction)/2 through at_force, else recover. Compare δ=F/k+x against material displacement, tracking x separately on release. No nominal step input. Use aligned .ref and logs/metrics.txt. Earlier console estimates used the end of the scalar hold for comparison, superseded by aligned pre-step outputs.

|k=1000 N/m|Network|Scalar material|Scalar envelope|
|---|---:|---:|---:|
|First peak N|1.238972|1.231003|1.791308|
|First .25 s N|.890958|.883086|1.106192|
|First .69 s N|.809211|.801693|1.001304|
|First RMS error N|—|.009320|.258035|
|Second peak N|1.104557|1.097143|1.550221|
|Second .69 s N|.808426|.800908|1.000909|
|Second RMS error N|—|.008714|.233085|

First peak error +.00797 N material versus −.55234 N envelope. Second peak error +.00741 N material. Late hold is a finite-time equilibrium proxy. Time from ramp end to 63.2% of observed change by .69 s was .123 vs .1225 s for relaxation and .19625 vs .18775 s for creep. Under measured force, pole and scalar closure at .05/.25/.69 s in mm were 2.18646/2.20286, 3.41036/3.33351, 4.09945/3.92471. At .90 s free residual pole shortening .73358 vs scalar x=.72250 mm. These differ by .01108 mm. No equality of internal fields implied.

## M5 • ordered response passes, calibration partial

Network computes the rigidity matrix B from rest directions. With unit opposed y-pole load vector l, set kₑ=k lᵀ(BᵀB)⁺l. Factors 1.260379 coarse, 1.627505 fine. Zero-load reference geometry persists. Friction and D₀ never enter the calculation. Report apparent initial stiffness using (1+γ)F divided by material shortening at .69 s, i.e. twice the observed late secant for γ=1. This is a model-based diagnostic, not an instantaneous stiffness measurement.

|Target N/m|Peak N|Late N|Apparent N/m|Error|Material RMS N|
|---:|---:|---:|---:|---:|---:|
|500|.72972|.44967|506.36|+1.27%|.00636|
|1000|1.23897|.80921|1012.85|+1.28%|.00932|
|1500|1.61607|1.10387|1519.57|+1.30%|.01124|
|1000 fine|1.21265|.79806|1021.27|+2.13%|.01557|

One multiplier works approximately across these coarse targets under this protocol. The mesh factor changes and the force-driven late response gives 975.42 N/m at target 1000. Other aspect ratios untested. No universal multiplier or production calibration inferred.

## M6–M7 • material shortening and exposure

bonds.pole_shortening retains the original pair attaining min/max y. δₘ=max(0,.050−‖p₊−p₋‖) in m uses no skin. M6 pass. Translation (1,2,3) m and rotation vector (.3,.5,.9) rad give zero within 1.81e−16 m. Scaling the y axis by .96 gives .002 m within 1e−14 m. The chord can miss local indentation, especially after rolling away from the original poles. It cannot be assumed to follow the contact patch.

M7 pass for the declared gate. qualify.run computes Ln=Σdt(δₘ/.005)^2.7 only while each inward reaction exceeds 1e−6 N. No normal increment under unilateral or unloaded motion. Deformation and memory continue. Ls sums positive jaw dissipation using relative tangent velocities and workpiece forces at each solver contact, including unilateral sliding. For NP, bilateral first/last times .38975/.85375 s. Before bilateral contact Ln=0 and Ls=.000010362 J. At last bilateral sample Ln=.000792964 s and Ls=.000020855 J. At 1.13 s Ln unchanged, Ls=.0000208595 J. Both carry through without reset. With illustrative D₀=.2, β=.5, η=100 the approved damage evaluator gives .2019835 after N and .901891 after subsequent P. Incremental versus cumulative agreement within 1e−12. Unilateral normal damage remains a research ambiguity.

## Continuous handling protocol

See experiments/volumetric/{hardening,qualify,control14}.py, configs/cartesian-synthetic.json, mesh arrays and generated XML. Full XYZ free nodes with incident tetrahedral masses ρ|V|/4 normalized to nominal mass. Default experimental dt=.25 ms. Native elliptic contacts, .5 mm skin, 30 iterations, tolerance 1e−10, solref .003 1, solimp .98 .99 .001. Priority 2 rigid geoms over 1 flex, fixed support μ=.4. No native elasticity. Contact frame force on flex and pre-step solver Jv use matching three-row geom–flex contacts. Slip is load-weighted tangent speed. Frictional power sums max(0,−fₜ·vₜ) for jaws only. Solver slip can include numerical compliance.

Start at (0,.05) m. Gap command initially .054 m. At .25 s ramp target over .1 s. Gap rate .12(F−target) clipped ±.045 m/s. Minimum .042 m. N normal and T traction target .35 N unless overridden. T lifts jaws at .01 m/s from .65 to .95 then returns by 1.25. N/T unload at .75/1.25 s over .1 s then open at .12 m/s to .060 m for lateral clearance, ending at 1.13/1.63 s. No vertical withdrawal between probes. P commands 1.5 N and follows the approved spatial parabola x=.30u, z=.05+.40u(1−u), synthetic one-second quintic from .65 s. Unload at 1.70 s, open to .100 m, withdraw .055 m vertically over .25 s starting .6 s after release. P lasts 2.75 s including observation. After latching above .5 N each, immediately inhibit closure on loss, abort after 3 ms consecutive loss or no latch by .64 s. Hold measured carriage position and open on abort. Shared stationary support with receiving region. No production classifier or conveyor dynamics.

## M8 • partial friction evidence

Same synthetic k in N/m, μ, target per jaw in N as shown. 2×.4×.35=.28 N below .61638 N weight. T here denotes summed vertical force. Compare .80–.95 s mean ± temporal SD to μ(NL+NR). Last column minimum support. All forces N. Full features including gap and slip in evidence/features.csv.

|μ|target|k|actual F|gap mm|T ± SD|predicted|S min|
|---:|---:|---:|---:|---:|---:|---:|---:|
|.2|.20|750|.19864|50.545|.05875 ± .00964|.07946|.54449|
|.2|.20|1250|.19941|50.716|.05370 ± .01010|.07977|.54785|
|.2|.35|750|.34697|50.148|.13779 ± .01456|.13879|.44744|
|.2|.35|1250|.34865|50.477|.13765 ± .01819|.13946|.39669|
|.4|.20|750|.19843|50.537|.15660 ± .01995|.15875|.45436|
|.4|.20|1250|.19908|50.716|.15529 ± .01976|.15927|.44975|
|.4|.35|750|.34751|50.139|.27702 ± .02918|.27801|.31858|
|.4|.35|1250|.34863|50.463|.27573 ± .03656|.27891|.31960|

The .35 N signals separate these friction settings. At .2 N target and μ=.2, shortfalls reach 33%, with slip 16–19 mm/s against 10 mm/s upward command. Direction changes and specimen motion matter. Temporal spread is not calibrated observation noise. No likelihood selected.

## M9 • history sensitivity demonstrated

Same k=1000, μ=.6 and terminal target. Values below are terminal increments only. Each P lasted 2.75 s. All five reached the receiving region, were airborne over .85–1.45 s, had positive support at release and zero final jaw reactions (1e−8 N screen). Diagnostic screen checks final x within 55 mm of .30 and peak COM height >.10 m. No production success or independence claim.

|Prior actions|ΔLn s|ΔLs mJ|Final x mm|Mean slip mm/s during .8–1.6 s|
|---|---:|---:|---:|---:|
|None|.297615|.54368|300.25|.725|
|None, .060 opening command|.263636|.69977|300.32|.731|
|N|.023537|20.84279|301.70|9.507|
|T|.022175|20.99349|301.02|9.915|
|NN|.016652|18.85674|300.55|9.085|

In NNP, second N achieved only .161 N average during .60–.75 s and temporarily lost support. Boundary support recovered and jaws unloaded. Ongoing motion, changed orientation, pose, gap, elapsed settling and internal memory all affect the subsequent grasp. NP peak material-axis tilt over the run reached 29.18 degrees. The opening control moves jaws from initial 54 to commanded 60 mm during unloaded settling. It does not reproduce all pregrasp conditions. NP jaw work grew from .151 mJ before motion to 6.670 at 1.15 s and 20.088 at 1.65 s. The terminal learner cannot safely assume unchanged exposure distributions. No extra conditioning dimension adopted.

At μ=.1 without probes, loss triggered abort at .79025 s. Gap command never decreased thereafter, peak z=.0205 m, final x=.00534 m and support .61633 N. No pickup, no retry. This is a feasibility observation only.

## M10 • numerical qualification incomplete

Coarse 27 vertices, 48 tetrahedra vs fine 99 and 192. Normal F and material shortening means over .8–1.6 s. A columns use illustrative (β s⁻¹, η J⁻¹) pairs (.1,1), (.5,100), (2,500). Each case reached the receiving area. Wall times are local single diagnostic loops. All raw inputs remain synthetic.

|mesh, dt μs|F N|δₘ mm|Ln s|Ls mJ|A1|A2|A3|wall s|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|coarse 250|1.49764|2.995|.297615|.54368|.030305|.203175|.867068|4.18|
|coarse 125|1.49766|2.994|.297577|.54446|.030302|.203235|.867384|8.07|
|coarse 62.5|1.49766|2.995|.297594|.54631|.030306|.203428|.868343|15.12|
|fine 62.5|1.49811|2.992|.298743|3.23523|.033110|.472894|2.215101|24.98|

At equal timestep mean force differs by .00045 N, shortening by about 3 μm and work by 2.689 mJ (5.92×). Inertia excess remains 24.54–25.18% coarse and 24.96–25.02% fine. No inverted element observed at 20 ms snapshots. The separate equal-mass fine compression fixture failed at .0045 s at 250 μs with huge acceleration. Excluded from economic and physical results. A single refinement to 62.5 μs completed. This is a material numerical risk.

## M11 • deterministic equivalence passes, cost remains high

benchmark14.py on Linux ARM64, alternating modes three runs each. Exact equality of final qpos, qvel, all bond memories, Ln, Ls and action summaries. No per-step digest, movie or raw arrays in lean. Only final JSON summaries. Median seconds per trial, from logs/metrics.txt. Setup includes compilation, reset, mass assignment and linear compliance. Loop includes controller and diagnostics. Medians need not sum.

|Mode|Setup|Compile incl. reset|Physics|Internal incl. pole|Contacts|Loop|Serialization|Total|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Diagnostic|.0191|.00755|1.461|.697|4.439|7.087|.1185|7.217|
|Lean|.0154|.00753|1.479|.715|4.417|6.919|.00226|6.936|

Lean saves about 3.9%. Approximate costs for illustrative stiffness × friction × force × draws at 6.93628 s each. Ideal division by workers omits scheduling and contention. No parallel scaling measured.

|Grid|Serial h|8 workers h|32 workers h|
|---|---:|---:|---:|
|3×5×10×20|5.78|.72|.18|
|5×10×10×100|96.34|12.04|3.01|
|10×10×20×250|963.37|120.42|30.11|

History replication and finer meshes would add substantial cost. Outstanding decisions include acceptable fidelity and compute budget, meaning of pole compression under rolling, abrasion accuracy, effective stiffness mapping across geometries, controller and support boundaries, trajectory timing, probe likelihoods, and history representation. Economic calibration, estimation and optimization remain separate.
