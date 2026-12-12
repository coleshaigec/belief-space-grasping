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
