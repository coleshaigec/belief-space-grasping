"""Reduced-order unilateral mechanics in SI units, independent of the simulator."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace


def finite(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number")
    try:
        number = float(value)
    except OverflowError as error:
        raise ValueError(f"{name} must be a finite number") from error
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def nonnegative(value: float, name: str) -> None:
    if finite(value, name) < 0:
        raise ValueError(f"{name} must be nonnegative")


def positive(value: float, name: str) -> None:
    if finite(value, name) <= 0:
        raise ValueError(f"{name} must be positive")


def _relax(initial: float, target: float, elapsed: float) -> float:
    if elapsed < 1:
        return initial + (target - initial) * -math.expm1(-elapsed)
    return target + (initial - target) * math.exp(-elapsed)


@dataclass(frozen=True)
class ConstitutiveParameters:
    gamma: float
    tau: float
    beta: float
    p: float
    epsilon_ref: float
    eta: float = 0.0  # Explicit legacy normal-only limit.

    def __post_init__(self) -> None:
        nonnegative(self.gamma, "gamma")
        nonnegative(self.eta, "eta")
        positive(self.tau, "tau")
        nonnegative(self.beta, "beta")
        positive(self.epsilon_ref, "epsilon_ref")
        if finite(self.p, "p") <= 1:
            raise ValueError("p must be greater than one")


@dataclass(frozen=True)
class WorkpieceState:
    x: float = 0.0
    damage: float = 0.0
    normal_exposure: float = 0.0
    abrasion_exposure: float = 0.0

    def __post_init__(self) -> None:
        nonnegative(self.normal_exposure, "normal_exposure")
        nonnegative(self.abrasion_exposure, "abrasion_exposure")
        nonnegative(self.x, "x")
        if not 0 <= finite(self.damage, "damage") <= 1:
            raise ValueError("damage must be in [0, 1]")


def eta_from_energy(energy: float) -> float:
    positive(energy, "E50")
    return finite(math.log(2) / energy, "eta")


def symmetric_sliding_work(mu: float, force: float, distance: float) -> float:
    """Ideal two-jaw Coulomb comparison only."""
    nonnegative(mu, "mu")
    nonnegative(force, "force")
    nonnegative(distance, "distance")
    return finite(2 * mu * force * distance, "work")


def frictional_power(
    contacts: Iterable[tuple[Sequence[float], Sequence[float], Sequence[float]]],
) -> float:
    """Sum W for supplied jaw contacts (force on material, material minus jaw velocity, unit normal)."""
    total = 0.0
    for force, velocity, normal in contacts:
        f, v, n = (
            [finite(x, "vector component") for x in vec]
            for vec in (force, velocity, normal)
        )
        if len(f) != 3 or len(v) != 3 or len(n) != 3 or abs(math.hypot(*n) - 1) > 1e-10:
            raise ValueError("Expected 3-vectors and a unit normal")
        fn = math.sumprod(f, n)
        vn = math.sumprod(v, n)
        signed = math.sumprod(
            [x - fn * y for x, y in zip(f, n, strict=True)],
            [x - vn * y for x, y in zip(v, n, strict=True)],
        )
        total += max(0.0, -finite(signed, "tangential power"))
    return finite(total, "power")


def advance_exposure(
    state: WorkpieceState,
    parameters: ConstitutiveParameters,
    *,
    normal: float = 0.0,
    abrasion: float = 0.0,
) -> WorkpieceState:
    """Advance by seconds of normalized loading and joules of jaw dissipation."""
    nonnegative(normal, "normal exposure increment")
    nonnegative(abrasion, "abrasion exposure increment")
    hazard = parameters.beta * normal + parameters.eta * abrasion
    damage = state.damage + (1 - state.damage) * (-math.expm1(-hazard))
    return WorkpieceState(
        state.x,
        damage,
        state.normal_exposure + normal,
        state.abrasion_exposure + abrasion,
    )


@dataclass(frozen=True)
class ContactResponse:
    state: WorkpieceState
    force: float
    nominal_compression: float


@dataclass(frozen=True)
class KelvinSLS:
    stiffness: float
    unloaded_diameter: float
    parameters: ConstitutiveParameters

    def __post_init__(self) -> None:
        positive(self.stiffness, "stiffness")
        positive(self.unloaded_diameter, "unloaded_diameter")

    def recover(self, state: WorkpieceState, duration: float) -> WorkpieceState:
        """Free recovery; x is recoverable shortening, with no jaw coordinate."""
        nonnegative(duration, "duration")
        return replace(state, x=state.x * math.exp(-duration / self.parameters.tau))

    def at_compression(
        self, state: WorkpieceState, compression: float, duration: float
    ) -> ContactResponse:
        """Hold nominal jaw compression, including possible delayed recontact."""
        finite(compression, "compression")
        nonnegative(duration, "duration")
        tau = self.parameters.tau
        if compression <= 0:
            return ContactResponse(self.recover(state, duration), 0.0, compression)

        x = state.x
        active = duration
        if x > compression:
            gap = x - compression
            # Avoid cancellation near contact and quotient overflow at large gaps.
            log_ratio = (
                math.log1p(gap / compression)
                if gap <= compression
                else math.log(x) - math.log(compression)
            )
            separation = tau * log_ratio
            if duration <= separation:
                return ContactResponse(self.recover(state, duration), 0.0, compression)
            x = compression
            active -= separation

        gamma = self.parameters.gamma
        equilibrium = compression * (gamma / (1 + gamma))
        x = _relax(x, equilibrium, (active / tau) * (1 + gamma))
        exposure = 0.0
        if active:
            exposure = (
                active * self._normalized_strain(compression) ** self.parameters.p
            )
        return ContactResponse(
            replace(advance_exposure(state, self.parameters, normal=exposure), x=x),
            self.stiffness * max(compression - x, 0.0),
            compression,
        )

    def _normalized_strain(self, compression: float) -> float:
        return (compression / self.unloaded_diameter) / self.parameters.epsilon_ref

    def at_force(
        self, state: WorkpieceState, force: float, duration: float
    ) -> ContactResponse:
        """Hold a strictly positive per-finger force; use recover() for unloading."""
        positive(force, "force")
        nonnegative(duration, "duration")
        elastic = force / self.stiffness
        tau = self.parameters.tau
        equilibrium = self.parameters.gamma * elastic

        def delayed(time: float) -> float:
            return _relax(state.x, equilibrium, time / tau)

        exposure = 0.0
        if duration:
            if state.x == equilibrium:
                exposure = duration * self._normalized_strain(
                    elastic + equilibrium
                ) ** (self.parameters.p)
            else:
                from scipy.integrate import quad

                # Resolve the transient even when the hold spans many creep times.
                points = [
                    point for point in (tau, 8 * tau, 32 * tau) if point < duration
                ]
                exposure, _ = quad(
                    lambda time: (
                        self._normalized_strain(elastic + delayed(time))
                        ** self.parameters.p
                    ),
                    0,
                    duration,
                    points=points,
                    epsabs=0,
                    epsrel=1e-10,
                )
        x = delayed(duration)
        return ContactResponse(
            replace(advance_exposure(state, self.parameters, normal=exposure), x=x),
            force,
            elastic + x,
        )
