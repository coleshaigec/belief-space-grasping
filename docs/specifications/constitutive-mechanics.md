# Approved Phase 2 constitutive mechanics

| Symbol | Meaning | Units and domain |
|---|---|---|
| a, b, c | Ellipsoid semiaxes | m, positive |
| m | Workpiece mass | kg, positive |
| k | Specimen instantaneous effective stiffness | N/m, positive |
| μ | Specimen Coulomb friction coefficient | dimensionless, nonnegative |
| d₀ | Unloaded reference diameter in the compression direction | m, positive |
| δ | Nominal whole-workpiece compression under jaw control | m, positive in compression |
| x | Recoverable delayed shortening | m, nonnegative |
| Fₙ | Normal force on each finger under the symmetric compression convention | N, nonnegative |
| γ, τ | Population relative creep compliance and creep time constant | γ dimensionless and nonnegative, τ in s and positive |
| β, p, ε_ref | Damage rate, exponent, and reference strain | β in 1/s and nonnegative, dimensionless p > 1, dimensionless ε_ref > 0 |
| D | Irreversible damage | dimensionless, 0 ≤ D ≤ 1 |

## Governing equations

```text
Fₙ = k max(δ - x, 0)
dx/dt = (γ Fₙ/k - x)/τ
δ = Fₙ/k + x                 for positive prescribed Fₙ
ε = δ/d₀                     during active compressive contact
dD/dt = β (1 - D) (ε/ε_ref)^p  during active compressive contact
dD/dt = 0                     otherwise
L = integral of (ε/ε_ref)^p over active compressive contact
D_next = 1 - (1 - D_current) exp(-β ΔL)
```

Initialize x and D to zero unless explicitly configured. Carry both states across loading events. During free recovery, x(t) = x(0) exp(−t/τ), with constant D. After separation, x describes actual residual shortening. The imposed jaw coordinate remains a separate quantity. At fixed positive δ, an initially separated specimen with x > δ recovers freely until x = δ. Damage exposure starts only after positive compressive force develops. A zero-duration change can alter the instantaneous force or compression while leaving the internal state unchanged.

Reference strain normalizes exposure at every positive compressive strain. Damage has no feedback into stiffness or friction. The nominal model excludes shear damage, rupture, distributed damage, and permanent mechanical deformation.

## Pending integration

The project owner must supply mechanism geometry, the rule for determining d₀ from pose and contact direction, MuJoCo normal-contact coupling, prescribed handling trajectory, probing and sensing, and terminal outcome criteria. The standalone equations establish no equivalence with MuJoCo native compliance. Numerical population calibration and workstation pose admissibility are also pending.
