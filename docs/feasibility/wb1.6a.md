# WB1.6a | passive cradle and reduced-state investigation

**Recommendation A for nominal geometry with standardized preclosure opening.** Test a kernel on (k, μ, Fg, G) first in that restricted regime. Retain x and pose in diagnostics and use x for sequential probes. No production conditioning is frozen. A smaller specimen lost support during two traction samples. The broader size range remains unqualified. See the [stochastic plant specification and A/O/R verification ledger](../specifications/reduced-plant.md).

## Scope and evidence

Local Mac, 18 analyzed synthetic sequences plus one initial nominal NP pilot excluded from comparisons. One geometry, force and contact regime anchors the history comparison. There are no frequency estimates, mesh refinements or empirical calibrations here. The WB1.4 reference mechanics, plant warnings about native passive force, scalar quadrature and [previous numerical limitations](wb1.4.md) apply. Integration uses 27 weighted vertices, 48 tetrahedra, Δt=.00025 s, k=1000 N/m, γ=1, τ=.2 s, damping .25 N s/m, jaw μ=.6 except where listed, support μ=.4. Each initialized mesh evolves continuously with external Python forces throughout the action sequence and return. No state resets, anchors, hidden springs or pose corrections.

The diagnostic runner is experiments/volumetric/cradle16.py using the existing hardening.build, reactions and qualify.run. Complete numerical results in outputs/wb16/evidence/physical.json include each step, pose/motion vectors, memory, contact summaries and the three terminal increments. The archive also supplies extraction.png, comparison.png, full nominal P poses and XML, representative mesh files and histories. Rendering uses recorded generalized coordinates, without any dynamics replay from the incomplete XML alone.

## C1 • geometry and clearance

Four fixed horizontal rectangular supports stand on the origin of the conveyor. The exposed inner edges bound a shallow central pocket, giving separated gravity contacts that resist rocking and lateral roll. Each x pad occupies 20–32 mm in absolute x and ±9 mm in y, one per side. Each y pad occupies 16.5–28 mm in absolute y and ±9 mm in x. All rise 6.2 mm from the table. Same priority, contact law and friction as the table. No actuator. See configs/cradle-synthetic.json. No initial penetration or contacts at initialization. The lowest collision skin starts 2 mm above the table on **both** supports. Initial settling therefore includes flight. Continuous support is assessed during probing after approach begins at .25 s. This paired comparison differs from WB1.4 which initialized at the table.

|Scale|Full material axes, mm|Mass, g|History|Minimum whole-plane margin, mm|Result|
|---|---|---:|---|---:|---|
|.96|57.6 × 48 × 38.4|55.59|NTP|8.785|Extraction clear, traction support intermittent|
|1|60 × 50 × 40|62.83|P, NP, TP, NNP and controls|8.773|Clear, supported during nominal probes|
|1.04|62.4 × 52 × 41.6|70.68|NTP|8.770|Clear, supported|

Geometry scales all axes at constant 1000 kg/m³, with .5 mm collision skin per face. The scale variants are synthetic mechanical challenges, without a production admissibility claim. The robot's two 36 × 12 × 70 mm jaw boxes translate along y, centered at ±(half gap+6 mm). Each bottom is at z−35 mm. Horizontal extent is carriage x ±18 mm. The bridge and stem begin at least 35 mm **above** jaw center. Carriage, rail and fixed posts are separated vertically or laterally (nearest post edge x=−80 or 380 mm). Bounding the four pads by the entire plane z≤6.2 mm gives a conservative separation for every horizontal position and gap.

All tested N/T approaches, holds, upward and downward strokes, release, withdrawal, P establishment, rising extraction, transport and return command z≥50 mm. Nominal margin 8.8 mm. Z tracking reduced the smallest recorded margin to 8.770 mm, including return. The same inequality covers vertical extraction at fixed x. The executed rising path remains the original parabola, without inserting a vertical segment. No unexpected rigid contact occurred. C1 passes for these sweeps only. The platform's general 40 mm lower limit gives a **negative** bound of −1.2 mm. The diagnostic clearance guard rejects commands below the verified domain or nonpositive observed margin. The guard was added after the runs. plots16.py checked archived action samples against it, with return minima already recorded during integration. No hardware-wide claim.

The force servo starts at .25 s, ramps over .1 s and releases at .75 s for N, 1.25 s for T, 1.70 s for P. N/T commands .35 N per jaw unless specified. T rises 3 mm over .65–.95 s then reverses. Probe durations 1.13 and 1.63 s, ending with 60 mm commanded gap. P uses 1.5 N, x=.30u and z=.05+.40u(1−u) m with the WB1.4 one-second quintic u starting at .65 s. Existing withdrawal ends at 2.75 s. The additional diagnostic return traverses at 105 mm height for .6 s and descends/opening changes to the initial 50 mm center and 54 mm gap over .4 s. End x≈0, z=50.0194 mm, gap=54.0134 mm. This is a tracked approach to ready, not a reset. Count 3.75 s if return is included in occupancy. Terminal work summaries end at withdrawal. Separate T-only runs end after probe withdrawal.

## C2 • paired stabilization

Displacement from initialization, mass-weighted proper rotation fitted to rest vertices, translational speed and instantaneous rigid component ω=I⁻¹Σm(r×v) at the exact post-probe boundary. The fit includes deformation uncertainty. x̂ is a scalar replay of measured bilateral mean finger loads, not a direct measurement of network memory. Ln and Ls are cumulative WB1.4 material-pole contact exposure and jaw dissipation. Units below are mm, degrees, mm/s, rad/s, µm, milliseconds of normalized exposure, mJ and N respectively.

|Support/history|Lateral|Δz|Angle|Speed|ω norm|x̂|Ln|Ls|Support|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Either, arrival|0|0|0|0|0|0|0|0|0|
|Flat N|6.171|−3.526|19.585|40.534|2.083|64.24|.832|.3964|.548|
|Cradle N|.418|−1.415|.609|.250|.0140|63.76|.632|.0040|.616|
|Flat T|5.598|−3.533|18.448|22.591|1.121|70.16|2.578|2.1301|.704|
|Cradle T|.366|−1.421|.508|.119|.0059|71.72|2.069|2.0291|.616|
|Flat NN|4.265|−3.730|20.892|.181|.0087|16.91|.849|.4602|.616|
|Cradle NN|.393|−1.416|.518|.177|.0099|54.96|.937|.0079|.616|

Both jaw reactions were zero at all probe endpoints. At the no-probe .25 s preclosure check the initial impact/settling reaction was 1.887 N flat and .627 N cradle. Flat support was intermittent during early approach, so a comparison of the release states alone includes settling effects. Relative to the first .25 s pose, after the next preclosure dwell, 3D shifts N/T/NN were 6.181/6.398/3.915 mm flat and .118/.177/.179 mm cradle. Lateral motion and orientation disturbance decreased in all three pairs. Residual angular speed after NN did not decrease. No quantitative stabilization threshold was imposed.

## C3, A5 and O5 • supported stroke and feature correspondence

Full upstroke .65≤t<.95 s. Force on the material is recovered from MuJoCo's contact frame, relative velocities from the constraint Jacobian times pre-step velocity. The mean reaction window is .75≤t<.85 s. For each jaw within each step compute ΣN_c‖v_t,c‖/ΣN_c, zero with no load. Integrate that speed for the estimated loaded path. Coulomb work uses μΣN_c‖v_t,c‖Δt over both jaws. Numerical work sums positive −F_t·v_t contributions. This is a correspondence test on shared solver data. It cannot independently validate either sliding speed or tissue injury.

|Fixture|Min support N|Mean upward N|Actual jaw travel mm|Loaded slip L/R mm|Coulomb mJ|Numerical mJ|Relative excess|
|---|---:|---:|---:|---|---:|---:|---:|
|Flat .2|.420|.137|2.891|2.665/2.656|.3756|.3736|.53%|
|Cradle .2|.376|.137|2.890|2.807/2.748|.3859|.3834|.67%|
|Flat .4|.278|.276|2.882|2.475/2.509|.6922|.6892|.43%|
|Cradle .4|.297|.274|2.877|2.603/2.616|.7336|.7285|.70%|
|Cradle .6|.153|.412|2.865|2.330/2.593|1.0168|1.0090|.77%|
|Small .6 after N|0|.310|2.884|.098/4.845|.6603|.6452|2.35%|
|Large .6 after N|.260|.412|2.863|2.425/2.556|1.0394|1.0341|.51%|

C3 passes for the specified nominal low and high friction fixtures. Vertical COM ranges .046 and .068 mm, unloaded jaws and final support .616 N. Reactions show brief losses of individual jaw load. Using the 3 mm command and mean measured loads gives .4157 and .8296 mJ, overestimating numerical work by 8.4% and 13.9%. Nominal cradle T support-contact work over the full probe was .164/.177/.191 mJ at μ=.2/.4/.6. Deformation and sliding against the pads are plausible omitted pathways. No support damage term added.

**Small specimen limitation.** Upstroke support reached zero at .77975 and .78950 s. No sustained lift, but continuous support fails. Lateral displacement 1.081 mm and rotation 7.011° after NT. Support work .539 mJ during T. The asymmetry rules out substituting common commanded travel for loaded slip in this case. The larger NT fixture reached .276 mm and .365°. Do not extrapolate the nominal results.

O5 compares effective gap compression (unloaded y diameter plus 1 mm skin minus measured gap) and material pole shortening with scalar prediction under measured loads. N window [.60,.65) s, T window [.75,.85) s. Use zero scalar contact compression for loss of bilateral load. These summaries do not feed the nominal sensor model.

|Cradle case|Gap / pole / scalar mm|Vertical observed / ideal N|
|---|---|---|
|First N|.491 / .477 / .578|—|
|Second N|.377 / .366 / .467|—|
|T .2|.607 / .562 / .628|.1367 / .1393|
|T .4|.630 / .574 / .623|.2744 / .2777|
|T .6|.629 / .580 / .621|.4123 / .4166|
|Small T after N|.749 / .515 / .507|.3097 / .3960|
|Large T after N|.591 / .550 / .592|.4118 / .4144|

First and second N gap predictions exceed the measured values by .087 and .090 mm. Nominal T reaction is close to 2μ times measured mean force. The small geometry produces a substantial bias. Solver fluctuations and geometry dependence are model discrepancies, not estimates of stochastic sensor noise.

## S1–S4 • joint terminal records and conditioning

Each row passed the pre-existing diagnostic screen (no abort, peak COM above .10 m, final x within 55 mm of .30 m, positive final support, unloaded jaws). Zero support during .85–1.45 s flight. These are delivery-like trajectories, not production outcome labels. Each P took 2.75 s plus the separate 1 s return. Preserve the complete outcome and increments jointly. No inference about rare drops or failed pickup probabilities.

|History|Flat ΔLn s|Flat ΔLs mJ|Cradle ΔLn s|Cradle ΔLs mJ|Cradle final x mm|Scalar ΔLn s|
|---|---:|---:|---:|---:|---:|---:|
|None, 54 mm|.297886|.8932|.293501|.4978|302.159|.29035|
|N|.016396|19.7732|.261275|.4855|302.071|.25712|
|T|.016779|19.8385|.261297|.4837|302.222|.25715|
|NN|.015865|19.0925|.261286|.4839|302.262|.25713|
|None, command 60 mm|—|—|.261257|.4875|302.098|.25694|

WB1.4 flat ΔLn fell from .297615 s to .016652–.023537 s after probes and work rose from .544 to 18.857–20.993 mJ. The paired flat rerun confirms the qualitative problem. On the cradle the default no-probe difference persists in normal exposure. Commanding 60 mm at arrival (physical jaws begin at 54 and move during the .25 s approach) brings the no-probe result close to the post-probe rows. This isolates an apparatus variable that should be standardized before fitting a kernel.

S2 compares identical nominal P after N. Standard N, N with .2 s extra unloaded recovery and weak N (.35/e N) gave x̂=63.762,23.457,7.882 µm respectively, ΔLn=.261275,.261190,.261185 s and ΔLs=.48546,.48559,.48662 mJ. No large separation observed on these histories. Small memory differences may still matter at other forces, geometries or failure boundaries.

S3 exploits linear scaling of force-controlled memory and exponential recovery. Under proportional active histories a .2 s extra rest at τ=.2 s matches a factor e⁻¹ reduction in load. The initial match missed because the force servo and onset differed. Using the measured scalar prior estimates, .2+.2 ln(23.457/7.882)≈.418 s additional rest for strong N suggested one refined fixture. No physical state was overwritten. Strong-rest and weak gave x̂=7.8865 and 7.8822 µm, separation 4.36 nm. COM mismatch .02569 mm, relative fitted rotation .09975°, velocity difference .1833 mm/s, angular velocity difference .00978 rad/s, robot coordinate norm difference 1.39e−17 m and speed difference 1.05e−15 m/s. Edge-memory vector difference norm 26.69 µm. Strong-rest ΔLn=.2611573 s, ΔLs=.485606 mJ. Absolute differences .00002731 s and .001011 mJ, final COM separation .187 mm, same screen and duration. This approximate match leaves motion and memory differences. It cannot demonstrate statistical sufficiency.

S4 favors the simpler candidate only after apparatus standardization. If opening is not controlled, record preclosure gap. At small sizes, investigate support contact and tilt before adding history labels. Retain irreversible exposures for pricing. They do not drive the bond mechanics.

## Transport abstraction and uncertainty

Scalar replay uses actual inward mean force only under bilateral loading (>1e−6 N each), otherwise Kelvin recovery. It follows the whole sequence without resetting x. Compare with WB1.4 material-pole exposure using (δ/.005 m)^2.7. The scaled scalar model uses actual y diameter times ε_ref=.1, so scale changes affect the normalization. Nominal standardized ΔLn bias about −1.6%. Small and large NT biases +3.61% and −11.08%. Flat post-probe discrepancies exceed 1000%. Treat scalar transport prediction as a diagnostic, retaining measured joint exposure until broader comparisons are approved.

Never use transport path length for sliding. Store per-row numerical jaw work with mesh, time-step, geometry, controller, conditioning state and outcome. Retain the reference estimate and evaluate separately approved work-scale and susceptibility sensitivity cases on the same rows, including a zero-abrasion limit. Preserve dependence between outcomes, exposure and occupancy. Report raw work and η effects separately. WB1.4 found a 5.92-fold work change with mesh at equal Δt. Neither that ratio nor the supported sliding comparison supplies a calibration or statistical uncertainty bound. Do not import support work as jaw damage.

## Reproduction and data dictionary

Under local execution see outputs/wb16/evidence/commands.txt. Every new run needs fresh run and evidence directories. The archived raw example pad_P.npz contains frames at 20 ms spacing starting one step after initialization. Open histories with numpy.load. In *-history.npz, all T rows remain at 250 µs. Other rows are every eighth step. Columns in rows are global time, action index, local time, x/z/left/right generalized positions, four controls, inward left and right, support z, combined jaw z, load-weighted slip speed, pole shortening, cumulative Ln, cumulative Ls, jaw power, force target, COM xyz, memory norm and robot accelerations x,z. SI units. stats axes are time × (support,left,right) × (normal load, load times tangential speed, positive frictional power, pad vertical reaction). snap contains each action start and preclosure state plus terminal endpoint. Columns are COM, rotation vector, velocity, angular velocity, four robot positions, four velocities and edge memories. Solver reactions and row positions correspond to the pre-step evaluation, endpoint snap uses integrated coordinates. Full-step reductions precede decimation. No stored artifact is a production characterization.
