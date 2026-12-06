"""Reduced-order unilateral mechanics in SI units, independent of the simulator."""

import math
from dataclasses import dataclass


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

    def __post_init__(self) -> None:
        nonnegative(self.gamma, "gamma")
        positive(self.tau, "tau")
        nonnegative(self.beta, "beta")
        positive(self.epsilon_ref, "epsilon_ref")
        if finite(self.p, "p") <= 1:
            raise ValueError("p must be greater than one")


@dataclass(frozen=True)
class WorkpieceState:
    x: float = 0.0
    damage: float = 0.0

    def __post_init__(self) -> None:
        nonnegative(self.x, "x")
        if not 0 <= finite(self.damage, "damage") <= 1:
            raise ValueError("damage must be in [0, 1]")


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
        return WorkpieceState(
            state.x * math.exp(-duration / self.parameters.tau), state.damage
        )

    def _damage(self, state: WorkpieceState, exposure: float) -> float:
        if not self.parameters.beta or state.damage == 1 or exposure == 0:
            return state.damage
        return state.damage + (1 - state.damage) * (
            -math.expm1(-self.parameters.beta * exposure)
        )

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
        if active and self.parameters.beta and state.damage < 1:
            exposure = (
                active * self._normalized_strain(compression) ** self.parameters.p
            )
        return ContactResponse(
            WorkpieceState(x, self._damage(state, exposure)),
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
        if duration and self.parameters.beta and state.damage < 1:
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
            WorkpieceState(x, self._damage(state, exposure)), force, elastic + x
        )
