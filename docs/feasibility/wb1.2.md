# WB1.2 research decisions and volumetric contact audit

## Authority and limits

The researcher approved the WB1.1 engineering checkpoint 557c400794b96a0f400e5fd62a94ac15b67b2dc7. All 50 source files matched the reviewed archive before work. No additional checkpoint was necessary. The approved extension is in [constitutive mechanics](../specifications/constitutive-mechanics.md). Latents remain k and μ. Deformability persists through probing and transfer. Simulated reactions and material motion are physical truth within a chosen simulator. Actuator commands, future observations and predictions remain distinct.

Normal probing and supported vertical traction are separate actions. The latter is preferred for friction identification, subject to feasibility. Each probe must begin and end supported with jaws unloaded. Preserve mechanical and damage history across actions without artificial recovery. The approved path is the [WB1.1 spatial parabola](../cartesian-platform.md). The intended workstation transfers from an indexed conveyor to an unobstructed flat receiving surface. Placement there without unintended dropping constitutes success. Intermediate slip alone is insufficient for failure. No operational outcome thresholds have been selected.

All numbers below are synthetic diagnostics. The experiments use the original stationary common support and two marked regions as a surrogate for indexed dwell and receiving area. They do not model belt indexing or qualify the workstation. Each diagnostic starts fresh, without a reset during any stroke, return, transport or release. These separate fixtures establish no sequential probing policy or conditional reliability law. The software has no new production material, sensor, control, inference, grasp classifier or economic pathway.

## Implementation and provisional settings

The scripts are in experiments/volumetric. solid.py derives MJCF from the unchanged WB1.1 generator, retaining its XZ drives, jaw masses, limits, gains, guides, gravity compensation and support. It replaces the workpiece before compilation and replaces the integrator. The standalone Cartesian.observe method is for rigid regression only. No rigid substitute or hidden anchor is present. The release and support extensions replay controls from the original initial state to reproduce the handoff before continuing. No qpos is restored at release.

* Baseline flexcomp type ellipsoid, dim 3, full DOFs, count 3³, spacing (.030,.025,.020) m. Fine 5³, spacing (.015,.0125,.010) m. Center (0,0,.0205) m except free flight z=.10. Material semiaxes (.030,.025,.020) m. Nominal 1000 kg/m³ sets total mass via the scenario, distributed equally among the generated translating vertices. Collision radius .0005 m enlarges the unloaded contact envelope to .061 × .051 × .041 m. No pin, free rigid core, self-collision or equality condition. Self-intersection protection is absent. Monitor signed tetrahedron volumes relative to rest.
* Synthetic native elastic input Young modulus 40 kPa (also 20 and 80), Poisson ratio .30, damping parameter .001 (also 0). The installed engine warns about no passive forces or equalities at zero damping. Its measured reaction persists. Treat that control cautiously. Friction settings are explicit per case. Flex priority 1 overrides ordinary geom friction, including the table. Thus changing μ also changes support friction, an important confound. Contact solref (.003,1), solimp (.98,.99,.001), elliptic three-component contacts. Native solver, 30 iterations, tolerance 10⁻¹⁰, discrete integration, .5 ms or .25 ms. Other values inherit the generated models and installed MuJoCo 3.17.0 defaults. Geometry, colors and servo parameters are recorded in the exact XML.
* Gripper starts (x,z)=(0,.05) m, full opening .054 m. A .25 s unloaded interval precedes actuation. At each step save q,v, set position controls, run mj_step and pair the solved contact records with pre-step positions and velocities. Integration gives Δq for the independent displacement estimate. Use equal nodal mass COM, linear momentum M times mean velocity and axis-aligned vertex spans. Track best-fit rotation relative to centered rest vertices by orthogonal Procrustes SVD, an overall shape orientation surrogate. No rigid tomato quaternion is assumed.
* The candidate effective normal force is F=(F_left,y−F_right,y)/2, retaining the two inward components separately. This uses the full physical reaction projected onto the closing axes. Two forces of 1 N mean 1 N compression. Displacement tests impose jaw positions and rates at sample boundaries during .25–.35 s approach, .35–.65 s hold and .65–.75 s release. Jaw dynamics still enter the within-step solver. This is a prescribed boundary diagnostic rather than an ideal infinite-mass constraint. Nominal compression is .051 m minus measured opening, incorporating collision skin. Physical diameter, gravity deformation and the operational zero of compression need owner review.
* Experimental force trials integrate a gap target with rate clip(.12(F−target),−.045,.045) m/s in [.01,.13] m. Position targets are half that gap per side. Target ramps up .25–.35 s and down over .1 s starting at .75 s for normal holds, 1.25 s for traction and 1.7 s for transport. After ramp-down open at .045 m/s. No search or rescue after loss. The independent wide-release control continues opening after the original run by 20 μm per jaw per .5 ms until .100 m full opening. None of these rules is an approved controller.
* At .65 s traction starts a 3 mm upward stroke over .30 s followed by a .30 s return. Speed commands change abruptly at corners. Position actuation tracks imperfectly. Transport instead uses WB1.1 quintic timing over 1 s from .65 s with x₀=0, z₀=.05, L=.30, H=.10 m. The same flex remains throughout. No SLS force is added. No actuator output is used as a contact measurement.

## Installed capability and local velocity

audit.py prints mj_printSchema, data shapes and installed binding docstrings. MJCF includes flexcomp, tetrahedral elasticity and per-flex contact. Compiled full fine mesh has 297 material DOFs plus four robot DOFs. Trilinear and quadratic versions compiled with 24 and 81 material DOFs. Their 50 ms vertical spans were 39.905 and 39.617 mm, versus 38.630 mm full. Only compilation and short evolution were checked for reduced versions. The full translating-node layout allows a direct mass and velocity audit. Reduced formulations need their own mass and interpolation analysis.

Bounded failed attempts are retained in the audit models and log. The installed schema rejected contact internal=false. Radial discrete attachments required CG and were not pursued. A separate minimal radial ellipsoid at the origin had a zero-length joint axis. WB1.1 implicitfast rejected flex elasticity and requested discrete. Euler on the fine mesh at .25 ms shrank to 24.122 mm vertical span after 50 ms without a warning. The severe distortion makes that setup unsuitable. No damping adjustment or custom material was substituted. The previously rejected scalar proxies in phase-2.2 and phase-2.3 remain separate and unchanged.

MjContact geom, flex, elem and vert each have two entries. A value −1 is a sentinel. The measured table case has geom [0,−1], flex [−1,0], elem [−1,0], vert [−1,−1]. A jaw sample has geom [10,−1], element 31 on side 1. The two-flex audit gave geom [−1,−1], flex [0,1], elem [40,32]. A plane trial also reported a vertex contact without an element. The measurement loop rejects unexpected pair types before geom lookup. It accepts the observed geom-first single-flex layout only. Inactive constraint rows are skipped. mj_contactForce returns a six-vector. With R the three rows of frame reshaped 3×3 and normal first, the force on side 1 is Rᵀ times the first three components. pos is the world contact point.

For the tested elliptic cone, efc_address locates three rows of the constraint Jacobian J. mj_mulJacVec computes Jv, in relative contact coordinates. Transform those rows by Rᵀ for world velocity. The rigid jaw velocity is already subtracted. No extra center velocity subtraction. For an independent check, audit.py applies mj_mulJacTVec to each unit constraint direction, rotates the rows into world axes, and recovers the nodal weights as one third the trace of each 3×3 XYZ block. Weights sum to one and their nonzero indices lie in the identified element or vertex. Weighted material velocity minus jaw translation matches Jv. This establishes solver interpolation for these sampled contacts. It does not establish a unique continuum surface point. The offset between the weighted position and reported contact point reached 1.533 mm. No unverified nearest-vertex velocity is used.

## Findings by fixture

Status describes the bounded checks, without implying tissue validation. Full numbers are in the review archive, particularly evidence/metrics.json, logs/audit.txt and the CSV tails. Intervals use a closed left and open right endpoint.

### B1 — Pass for free mobility, geometry approximate

Coarse 27 vertices, 48 tetrahedra, 85 total DOFs. Fine 99 vertices, 192 tetrahedra, 301 total DOFs. Both span 60 × 50 × 40 mm and match .06283185307 kg nominal mass within 10⁻¹⁵ kg. Initial center agrees with the specified center to roundoff. Over .05 s contact-free fall, maximum COM acceleration error from −9.81 was 1.07×10⁻¹⁴ m/s². At rest the tetrahedral volumes are 48.155 and 58.361 cm³ versus 62.832 cm³ (−23.4% and −7.1%). Equal mass per vertex gives principal inertias (20.672,26.219,30.757) and (21.251,26.952,31.617) × 10⁻⁶ kg m² versus continuous (12.881,16.336,19.164) × 10⁻⁶. The inertia excess is roughly 60% and 65%. Refining geometry alone does not repair the mass distribution.

### B2 — Partial equilibrium, reset passes

Mean upward support over .35–.50 s was .617025 N (SD .00648) versus .616380 N weight. End speed .01794 m/s indicates rolling. The .054 m opening allowed late unilateral contact after another 2 s, mean support .596289 N. With continued opening the final .25 s averaged .616377 N, peak speed .000049 m/s, no final jaw load. The center moved several millimetres laterally. Baseline minimum signed volume ratio .969. Repeated A, distinct 20 kPa B, reset A and freshly compiled A matched exactly for A (q, v, acceleration, targets and constraint forces), zero tolerance. Applied loads were cleared. This is not model mutation reuse.

### B3 — Pass for linear reaction reconstruction, partial for moments

The maximum norm of M(a−gravity) minus summed contact force was 5.08×10⁻⁷ N for support and 9.84×10⁻⁶ N for 40 kPa, 2 mm closure. COM moment residuals were .190 and .100 mN m, respectively, and up to 2.87 mN m in low-friction transport. These compare nodal orbital moments to contact forces applied at reported positions. Interpolation offsets and internal discretization limit that comparison. No exact angular balance claim.

### B4 — Pass for solver velocities, partial for physical material correspondence

Frozen configuration after 600 steps at .049 m commanded opening. With zero rates, jaw-only +.01 m/s vertical, common +.01 translation and nonuniform nodal v_z=.4y, local vertical results were 0, −.01, within 2.6×10⁻¹⁸ of 0 and −.009405 to +.009405 m/s while COM v_z was 2.55×10⁻⁷. Three-vector weighted reconstruction error below 4×10⁻¹⁸ m/s against 10⁻¹² tolerance. These are virtual velocities at a physical configuration. No pinning in the actual runs.

### B5 — Pass for positive, material-dependent compression

Mean bilateral N over .55–.65 s, with corresponding secant stiffness in N/m in parentheses.

|Young input|0.5 mm|1 mm|2 mm|
|---|---|---|---|
|20 kPa|.1031 (206)|.1834 (183)|.3376 (169)|
|40 kPa|.1726 (345)|.3226 (323)|.6083 (304)|
|80 kPa|.2816 (563)|.5408 (541)|1.0398 (520)|

For the central 2 mm case, opening 49 mm, left .61749 and right .59912 N. Effective stiffness depends on closure. At nearly equal .35 N traction loads the fine and coarse gaps differed by .395 mm. A grid value k cannot be identified with Young modulus. Separate mesh-specific compression calibration remains necessary.

### B6 — Fail for SLS equivalence

Using the original KelvinSLS with k=1000 N/m, γ=.5, τ=.2 s, d₀=.06 m, β=.03 s⁻¹, p=2.7, ε_ref=.1 and η=0, report.py propagates through the sampled gap history and separately through measured positive forces. At 40 kPa and 2 mm, F at .35 s was .569 N against 1.908 N, rising to .608 N by .65 s as the SLS relaxed to 1.394 N. Zero damping gave .562 then .610 N. Nonzero static stiffness and fast transient settling are evident. Under .65 N feedback, closure at .55 and .749 s was 1.803 and 1.805 mm against SLS .830 and .922 mm. The .35 N case gave .911 and .912 against .440 and .494 mm. This is a controlled finite-bandwidth load, not an ideal force step. After release the 40 kPa 2 mm vertex span recovered to 50.058 mm under gravity. No calibrated delayed recovery follows. Damping and inertia cannot be treated as the approved delayed compliance. A future decision could investigate a genuine internal-variable material or a verified deformable boundary coupled to one whole-path SLS. Neither was implemented or approved. Simply superposing a second normal reaction risks double counting.

### B7 — Pass for bounded bilateral control

With .35 and .65 N commands the respective settled left/right pairs over .55–.75 s were .37355/.32633 and .66431/.63549 N. Mean forces .34994 and .64990 N, max mean errors .000460 and .000694 N. Settling within 5% after ramp completion took .1035 and .091 s. Positive overshoot .00000153 and 0 N. No bilateral loss in that window or saturation in either trial. Transport gate required bilateral positive load, peak mean error below .05 N and positive volume ratios. Good scalar tracking does not imply symmetric individual loads.

### B8 — Partial supported traction

With μ_max=.4 and target ≤.35 N, nominal capacity ≤.28 N, .33638 N below weight. The following measured means use .80–.95 s. Minimum support and slip use the full .65–.95 s upward stroke.

|μ|Target N|Vertical traction vs 2μF measured mean (N)|Minimum support N|COM rise mm|Slip mm|Jaw work mJ|
|---|---|---|---|---|---|---|
|.2|.20|.07744 vs .07982|.5035|.138|2.811|.2240|
|.2|.35|.13968 vs .13984|.4622|.191|2.566|.3584|
|.4|.20|.15967 vs .16007|.4445|.214|2.539|.4063|
|.4|.35|.27940 vs .27948|.3256|.348|2.262|.6310|

Support never vanished during the upward stroke. Rotation reached .80–2.99°. At .4/.35 jaw rise was 2.873 mm, load-weighted mean normal tilt .000062° and summed tangential magnitude .27948 N in late sliding. Some constraints unloaded intermittently. In the four rows 42,28,47,31 of 600 upward samples had at least one nonpositive inward jaw reaction. The mean signal distinguishes friction here, but no single-sample estimator follows. The 80 kPa control reduced COM rise to .179 mm and increased work to .705 mJ. The probe returned to zero jaw reactions by 1.5 s. Support friction, mesh orientation, contact flicker and rolling remain confounds.

### B9 — Partial contact-work verification

Each eligible contact contributes once to mechanics.frictional_power. The instantaneous estimate uses left-sample velocities. Independently project the integrated generalized displacement Δq with the same frozen J, sum max(0,−f_t·(JΔq)_t) from raw records. This uses actual position changes, with shared contact interpolation. Both estimates exclude support. Slip length integrates the per-step normal-load-weighted mean tangential speed over jaw contacts, zero for no load. It is a diagnostic scalar. Exact Coulomb equality requires equal load and slip on both sides.

At .4/.35 over .55–.65 s, nominal sticking showed 3.42 μm slip and .112 μJ work (.111 μJ displacement estimate). This could include compliance drift. Late sliding .80–.95 s gave .42460 vs .39096 mJ, weighted slip speed 10.131 mm/s. Full stroke .63103 vs .58304 mJ (7.6% below), ideal comparison .62890 mJ. Five positive-work rows summed to 4.12×10⁻¹² J during ascent and were reported separately. The mismatch falls to 2.94% at .25 ms. No arbitrary drift subtraction, threshold or production abrasion calibration. Raw power sums agree with the stored per-step integrals to 10⁻¹² J. Evidence supports solver work diagnostics, without establishing continuum tissue abrasion.

### B10 — Partial transport demonstration

At 1.5 N and μ=.6, the whole specimen reached COM height .11898 m with mean force 1.49984 N, minimum side reaction 1.47759 N, no loss during commanded transfer and peak horizontal relative error .386 mm. Measured peak Cartesian accelerations 1.738 and 2.809 m/s² reflect this integrator and load. The WB1.1 unloaded implicitfast value cannot be reused. After release at 1.95 s the COM was (.30199,−.00023,.01949) m but still moving. Holding the last opening led to late single-jaw contact .0561 N. The wider continuation settled near (.30253,−.00559,.01875) m with zero jaw force and mean support .616380 N. At μ=.1 one inward force first vanished at .729 s, peak height .02039 m, final x=.01281 m. This was failed pickup with transient support fluctuations. The controller closed toward its lower limit after loss (minimum actual gap .00999995 m). No safety or retry logic has been chosen.

Full run jaw work .571 and 3.135 mJ, respectively. Optional **diagnostic only** normal exposure uses positive (.051−gap) with bilateral load, d₀=.05 m, ε_ref=.1, p=2.7. Integrals 1.1921 and .3422 s. The skin and gate conventions are provisional. They are never applied to the authoritative scalar model or a research result. No success predicate or Bernoulli artifact was produced.

### B11 — Partial numerical convergence

One bounded Linux ARM64 timing per case. Times depend on machine load. Wall loop includes telemetry, excludes serialization, model setup, rendering and analysis. RTF here is simulated time divided by time in mj_step.

|.4/.35 case|Compile + init ms|Step s/s|Step RTF|Loop s/s|Upward work mJ|Late gap mm|Zero-side samples|
|---|---:|---:|---:|---:|---:|---:|---|
|27 vertices .5 ms|9.14|1.253|.798|4.535|.6310|49.997|31/600|
|27 vertices .25 ms|4.13|2.177|.459|8.364|.6289|50.033|43/1200|
|99 vertices .5 ms|9.37|8.310|.120|12.951|.5480|49.602|12/600|

Late mean force .34935, .34984, .34805 N. Vertex widths 49.072,49.072,48.716 mm. Work differs by −.33% with step refinement and −13.2% with mesh refinement. Minimum signed volume ratio .935 in the finer run. The force loop masks substantial geometry and work variation. No production mesh, timestep, throughput estimate or convergence certification follows.

## Remaining owner decisions

Select a mass and contact discretization with acceptable angular balance, history-dependent constitutive coupling and effective stiffness identification. Establish admissible force and work errors, support contact representation, slip interpretation, validated release and withdrawal, timing, probe amplitudes and observation noise. Calibrate β and η and other population coefficients separately. Final handling predicates must respect the approved qualitative definition. Post-probe state conditioning, independent policy evaluation, estimator and economics remain outside this package.
