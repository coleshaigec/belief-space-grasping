# Approved Phase 2 reliability characterization contract

Use a persisted characterization scenario bank across compatible mechanical grid cells. Each scenario has a reproducible ID, ellipsoid semiaxes, mass, initial position and orientation, population configuration identity, and seed provenance. Generate mass jointly with geometry as effective density times 4πabc/3. Where inertia is needed, the homogeneous ellipsoid approximation gives Iₓ = m(b² + c²)/5 and cyclic permutations. Treat this as a modeling approximation. Use independent characterization and evaluation namespaces. Nominal variability covers geometry, mass, and initial pose. The scenario model excludes independent grasp-position error, perception error, actuator tracking error, artificial disturbances, and stochastic equations of motion. Calibration and admissible workstation poses remain pending.

## Conditional outcome

The axes in tensor order are kᵢ in N/m, dimensionless friction μⱼ, and constant commanded grasp force Fₗ in N. The grid supplies stiffness and friction explicitly. For each grid cell and scenario the eventual physical evaluator executes the prescribed pick-and-place trajectory and reports a terminal Bernoulli outcome.

```text
Z = 0   completed successful handling
Z = 1   completed handling failure
N[i,j,l] = completed trial count
B[i,j,l] = completed handling failure count
P_fail[i,j,l] = B[i,j,l] / N[i,j,l]   when N[i,j,l] > 0
```

Intermediate slip alone is insufficient to classify a handling failure. Infrastructure errors and incomplete trials contribute to neither count. Cells with zero completed trials are unavailable. Preserve completed trial records, counts, probabilities, axes, a scenario-bank identity, effective physical settings, protocol and outcome definition, provenance, schema, and completion status. Validate artifact integrity and compatibility before reuse. The compatibility identity includes physical inputs and excludes economic settings.

Exact-grid probability lookup supports expected-value computation. Explicit caller-seeded Bernoulli draws are approximate outcomes. Final policy evaluation uses independent physical MuJoCo trials. Synthetic fixtures verify the pipeline and are excluded from research inputs and reported estimates.

WB1.2 fixes the spatial parabola, deformability throughout, indexed conveyor origin, unobstructed flat receiving surface and successful placement without unintended dropping. Numerical terminal predicates, geometry calibration, trajectory timing, MuJoCo–SLS coupling, sensing and population calibration remain pending. Post-probe material state persists. Whether a three-axis characterization can represent that history remains open. No new conditioning axis is approved.

## WB1.7b proposed operational decision register

The [candidate configuration](../../configs/transport17.json) adopts the WB1.7a similar-ellipsoid population and prescribed motion. The common multiplier S is uniform on [.98,1.02]. Semiaxes are S(30,25,20) mm. Mass is 20π S³ g. Independent x and y are uniform ±.2 mm, z=22.5 mm, yaw uniform ±.02 rad and roll and pitch zero. The population-averaged kernel remains conditional on (k,μ,Fg). Each cell receives the same ordered characterization bank. G remains observable in probing and never indexes a terminal subgrid. Evaluation uses the separate evaluation namespace. Probe approach 54 mm, withdrawal and terminal preclosure 60 mm, nominal N forces .35 and .70 N per jaw, supported T .20 and .35 N per jaw. T=.20 is provisional. The [normal discrepancy investigation](../feasibility/wb1.7a.md) is closed with residual model error and unchanged nominal observation law.

### Proposed classifier v1

[delivery.classify](../../src/adaptive_grasping/delivery.py) operates on the P interval, sampled at 250 µs for 2.75 s. The 55 mm source and destination disks use world XY distances to (0,0) and (.30,0) m. Support is summed upward table and cradle reaction >1 µN. Bilateral means both inward jaw forces exceed 1 µN. Slip is diagnostic only. Use COM height above the settled .25 s sample. Define sustained as 12 consecutive samples (3 ms). The 5 mm rise test is a proposed operational distinction between cradle bounce and pickup, not a validated biological threshold.

1. Reject malformed, incomplete or nonfinite trajectories, lost clearance, invalid commands, apparatus interference, simulation warnings, missing source support or position at .25 s, nonpositive COM height, decreasing cumulative exposures and endpoints without unloaded jaws and support throughout the last 20 ms. The runner also checks initialization, preclosure and any simulated return. InvalidExecution or another raised error leaves the shard incomplete. Infrastructure failure is never a handling record.
2. Lift requires sustained unsupported rise ≥5 mm between .25 and 1.70 s. Without lift, support inside the pickup disk throughout the final 20 ms gives FAILED. Ambiguous displacement is invalid. Both historical aborts satisfy FAILED. An abort signal alone cannot establish a drop.
3. After lift, sustained unsupported loss of bilateral control before 1.70 s or sustained premature support outside destination before 1.70 s gives DROP. Also count a lifted workpiece without the intended destination release as DROP. Intended release requires no abort, COM inside destination at 1.70 s and either support then or bilateral control immediately beforehand. This permits designed release into the receiving region. Subsequent displacement out of the region without evidence of earlier loss is unresolved and excluded pending adjudication.
4. SUCCESS requires lift, bilateral acquisition by lift, peak z >100 mm, intended release, final 20 ms inside destination with support and unloaded jaws, and verified robot return. The peak and XY tests adapt the WB1.4 trajectory screen. The remaining criteria are candidates requiring review. Do not infer universal validity from the small qualification set.

### Time and exposure ledger

A trial stores (outcome,ΔLn,ΔLs,h_sim) plus scenario ID, geometry, pose, initial condition diagnostics and history. P alone contributes the terminal exposure increments. The diagnostic x is reconstructed by pre-step bilateral force replay only over preceding probes. The actual network remains continuous. ΔLn integrates positive pole shortening normalized by .1(2b) to power 2.7 during bilateral contact. ΔLs integrates dissipative jaw work, with mesh dependence and the existing sensitivity qualification. No change to the constitutive equations, economics or optimizer.

The prescribed P interval continues through opening, lift-away and endpoint observation even on abort. The destination return takes one additional simulated second when executed. Thus h_sim=2.75+I_return seconds, with I_return either zero or one. The abort instant is not the length of a regenerative cycle. [Routes](../../src/adaptive_grasping/delivery.py) proposes serial incremental workstation occupancy in seconds. Let r be residual station reset beyond simulated motions and common overhead, d the alternative-handling transfer, f and g the missing robot returns following failed pickup and drop, and c the drop retrieval and cleanup. All must be supplied explicitly. r may be zero. d, f, g, c must be positive under this candidate convention.

|Outcome|Remaining terminal time h|
|---|---|
|SUCCESS|h_sim + r, with return required|
|FAILED|h_sim + (1−I_return) f + d + r|
|DROP|h_sim + (1−I_return) g + c + r|
|DIVERT|d + r|

A failed pickup requires a safe open return, automatic alternative handoff and reset. A drop requires securing and recovering the displaced item and clearing the workspace. A voluntary diversion starts from a decision boundary. Use only station-blocking time. If tasks overlap, incremental amounts need adjustment before use. No added monetary drop fee. Direct diversion cost is distinct. Total cycle time adds common overhead and each realized probe once. Timing assumptions are overlay metadata, excluded from bank and physical-run identities. No default recovery or diversion times are approved.

### Completion and compatibility

[scc/transport17.py](../../scc/transport17.py) generates the ordered workpieces and unique trials and checks a reviewed image-bound bank at merge. Only principal P records with zero preceding x and empty history can become the full tensor. After external timing inputs, each row carries simulated and completed duration, retaining the physical record as a unit. Per cell N is the bank size and B counts FAILED plus DROP. The [population adapter](../../src/adaptive_grasping/transport.py) reconstructs bank identity, verifies all IDs across every cell and rejects duplicates. Pilot contrasts remain separate and cannot create production tensors. Publish only after independent digest review. Hashes detect changed content, not fraudulent inputs. See the [qualification report](../feasibility/wb1.7b.md) and [unexecuted launch instructions](../wb17b-launch.md).
