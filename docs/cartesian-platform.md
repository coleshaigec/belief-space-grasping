# Cartesian handling platform and evidence format

## Scope and reproducibility

WB1.1 approves the XZ spatial curve and the Cartesian mechanism class. Every numerical value below is a **synthetic engineering fixture** for verification. The full input is [cartesian-synthetic.json](../configs/cartesian-synthetic.json). No production values are selected. The application smoke commands and hash-parity evaluator remain separate. This module never imports a policy, invokes the standalone SLS, classifies delivery or estimates physical reliability.

The generator is [simulation/cartesian.py](../src/adaptive_grasping/simulation/cartesian.py). An example driver is [cartesian_fixture.py](../experiments/cartesian_fixture.py). From the repository root, after installing dependencies, a caller with an existing Scenario can use

```python
import json
from pathlib import Path
from adaptive_grasping.simulation.cartesian import Platform, Cartesian
from adaptive_grasping.trajectory import Parabola, Quintic

cfg = json.loads(Path("configs/cartesian-synthetic.json").read_text())
platform = Platform.parse(cfg["platform"])
robot = Cartesian(platform, scenario)
curve = Parabola(**cfg["path"])
law = Quintic(cfg["duration"])
target = curve.timed(0.0, law)
robot.command(*target.position, opening=0.10)
record = robot.observe()
robot.step()
```

A different scenario requires a fresh Cartesian instance. This compiles the supplied geometry, mass, inertial tensor and pose, avoiding mutable model reuse across scenarios. reset() clears MuJoCo data and restores initial position targets. No external material state exists. The generated XML stores the initial joint references and the free pose. Raw MJCF users must also set the four controls to the initial joint positions before stepping, as reset() does. No clipping of scenario poses, extra offsets, actuator noise or disturbances. Callers remain responsible for pose admissibility, clearances and compatible dimensions. The config checks basic domains and command ranges, without certifying mechanical feasibility.

## Mechanism and provisional engineering parameters

Right-handed world coordinates use x along transport, y across the jaws and z up. Distances in metres, mass in kg, force in N, time in s. The table top is z=0. Its center in plan is (.15,0), box half-extents (.32,.20,.018). Blue pickup and green destination disks at x=0 and .30, y=0, radius .055, half-thickness .0001 are visual markings without collision. Jaw centerline y=0. Scene gravity is −9.81 along z, dt=.001, implicitfast. The unloaded fixture uses only MuJoCo default native contact between collision-enabled geoms (table, ellipsoid, jaw boxes), with no mapping of k, μ or damage. No contact settings are calibrated. The named jaw and fruit geoms allow later collision filtering and coupling studies. No experimental contact surrogate is used.

The fixed rail is at z=.33, with half-extents (.26,.023,.015), centered over the table in x. Its end posts derive width and depth from the rail, reaching the rail center from the tabletop. The x carriage has half-extents (.032,.03,.024). The z slide moves a bridge of half-extents (.023,.085,.012) above jaw boxes of half-extents (.018,.006,.035). The visual cylindrical stem of radius .009 and length .27 rises from the bridge center. Rail, posts, carriage, bridge and stem are collision-disabled. Moving mass is lumped into carriage, bridge and each jaw. The mechanism has no rotational DOFs. All moving robot bodies have gravity compensation 1. The workpiece does not.

|Joint|Travel (m)|Mass (kg)|kp (N/m)|kv (N s/m)|Absolute actuator force limit (N)|
|---|---|---|---|---|---|
|x|−.045 to .345|.35|18000|215|75|
|z|.04 to .185|.20|12000|112|50|
|minus_y and plus_y, each|.005 to .065|.04|1800|16|10|

Initial (x,z,opening) = (0,.05,.10). Each position actuator applies a limited generalized force kp(target−q)−kv q̇ with unit transmission. Descendant masses also load parent axes. Command ranges equal joint ranges. Full opening g is the separation of the two inner planar faces. Commands (x,z,g) map to (x,z,g/2,g/2) in joint order. Jaw center positions are y₀−(q₋+w) and y₀+(q₊+w), with w the jaw half-width. Symmetric targets allow independent tracking errors under contact. This is an idealized parallel guide. Travel limits in MuJoCo are soft constraints.

Future force-control integration can use an external controller that reads the native contact records at time t, computes the next desired gap and calls command(x,z,opening) before stepping. Neither a feedback law nor allocation of grasp force across contacts has been chosen. Direct effort control would require changing the position actuators. The actuator force limit, position target and measured contact normal are distinct quantities.

The engineering scenario A is BankSpec evaluation namespace, index 0, seed 505, count 1, synthetic flag true. Fixed a=.03, b/a=5/6, c/a=2/3, density 1000 kg/m³, center (0,0,.02), XYZ rotation zero. The free ellipsoid receives the supplied unit wxyz quaternion and semiaxes. Mass is ρ4πabc/3. Body-frame principal inertia is m diag(b²+c²,a²+c²,a²+b²)/5 with coincident center of mass. This homogeneous approximation comes from scenarios.Geometry. Scenario B for reset tests uses seed 506, a=.024, center (.05,0,.02), z rotation .2 rad with other inputs unchanged. T2 alone disables gravity and places the free object at (0,.14,.08) to remove all contacts. A frame test uses an off-axis centerline .03 and rotated workpiece to detect axis or quaternion errors.

## Space and time

[trajectory.py](../src/adaptive_grasping/trajectory.py) uses Sample(position,first,second) in XZ order. spatial(u) differentiates with respect to u. timed(t,law) differentiates with respect to seconds. The open interval has no segment joins. Endpoints are included. Invalid u and out-of-interval quintic times raise ValueError. No extrapolation or post-motion hold is implicit.

    r(u)   = (x_start + L u, z_start + 4 H u (1−u))
    r′(u)  = (L, 4 H (1−2u))
    r″(u)  = (0, −8 H)
    ṙ      = r′ u̇
    r̈      = r″ u̇² + r′ ü

TimeLaw is any callable returning (u,u̇,ü). The caller supplies a consistent progression. Quintic(T) evaluates the following candidate, reflected around the midpoint for numerical stability.

    s = t/T
    u = 10s³ − 15s⁴ + 6s⁵
    u̇ = 30s²(1−s)²/T
    ü = 60s(1−s)(1−2s)/T²

For x_start=0, z_start=.05, L=.30, H=.10, T=1, endpoint commanded velocity and acceleration vanish despite nonzero spatial slopes. The midpoint is (.15,.15), velocity (.5625,0) m/s, acceleration (0,−2.8125) m/s². A constant hold would join with continuous position, velocity and acceleration, with no jerk continuity guarantee. The physical servo receives sampled position targets held over each step. The plotted command derivatives are those of the continuous reference. Finite tracking lag and changes of actuator load at sample boundaries remain possible.

## Observation contract

observe() runs mj_forward at the current state and command. This refreshes geometry, forces and acceleration before the next step. history.jsonl contains one record at each sample including both endpoints. time is accumulated simulation seconds, dt the integration interval. The driver evaluates reference time by integer index to avoid endpoint drift. command contains analytic position, velocity and acceleration. targets, q, v and a are the four joint targets, positions, velocities and instantaneous forward accelerations in the order above. opening is computed from measured geom centers. The free body's position, quaternion, angular (rad/s) and linear (m/s) velocities use world axes and wxyz orientation. relative and relative_velocity subtract the gripper frame origin (x,y₀,z) and its translational velocity. This frame stays world-aligned.

Each contacts entry identifies the ordered geom pair, world contact point (m), scalar compressive normal (N) and force_world (N) on the second geom, with the opposite sign on the first. The contact frame's rows are world basis vectors, so the world force is frameᵀ times the first three mj_contactForce components. A detected contact may have zero reaction. No slip or outcome label is inferred. Simulation truth is diagnostic only. Future policy observations need a separately approved boundary.

Overview and closeup camera positions are (.56,−1.04,.57) and (.32,−.15,.17), targeting rail mid-height and the initial pickup height, vertical field of view 36°. The offscreen buffer is 1280×720. Fixture output is 960×540, every 40 steps, 25 fps including the t=1 endpoint (26 frames). The close-up and overview use the same simulation state. Lighting, colors and disk thickness serve visualization only. Rendering is optional and the driver compares all telemetry with an unrendered run.

## Characterization evidence

[characterization.py](../src/adaptive_grasping/characterization.py) uses schema 2. Scenario bank schema 1 and the original seed and ID derivations remain unchanged. Each new characterization stores evidence-bank.json even when the input was supplied externally. The loader validates its existing content ID and schema, characterization namespace, count and synthetic compatibility. If the run also contains scenario-bank.json the two must agree. The caller supplies trusted expected Compatibility. The complete manifest contains SHA-256 of the ledger and NPZ bytes and a manifest_id computed over canonical sorted compact JSON excluding that ID. This detects corruption and inconsistency. It is not an authentication signature.

The loader requires a completed artifact, schema and compatibility match, exact axes, types, shapes, counts, probabilities and checksums. It streams the CSV, marking one Boolean per (i,j,l,scenario), rejects duplicate or invalid keys and nonbinary labels, demands exhaustive coverage, and compares summed failures to the tensor. Memory for coverage scales with cells times scenario count. P=B/N remains unsmoothed. Empty or interrupted cells stay unavailable. Synthetic artifacts require explicit verification opt-in and are excluded by default. The evaluator and caller must truthfully declare provenance. No research evaluator exists. Legacy schema 1 characterizations are rejected. Preserve them separately and regenerate under schema 2 from approved inputs when appropriate. Never infer absent trials from counts.
