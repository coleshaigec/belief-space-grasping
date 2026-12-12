"""Incoming quality, fixed hidden mechanics and conditional residual value."""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import quad
from scipy.special import betainc, betaincinv, ndtr, ndtri

from adaptive_grasping.characterization import Grid
from adaptive_grasping.mechanics import WorkpieceState, finite, nonnegative, positive
from adaptive_grasping.scenarios import NAMESPACES, BankSpec, Geometry, Scenario


@dataclass(frozen=True)
class DamageMarginal:
    """Scaled continuous beta distribution. Both shapes equal one gives uniform."""

    low: float
    high: float
    alpha: float
    shape_b: float

    def __post_init__(self):
        for x in (self.low, self.high, self.alpha, self.shape_b):
            finite(x, "damage marginal")
        if not 0 <= self.low < self.high <= 1 or min(self.alpha, self.shape_b) <= 0:
            raise ValueError("Invalid support or shape")

    def cdf(self, z: float) -> float:
        finite(z, "damage threshold")
        if z <= self.low:
            return 0.0
        if z >= self.high:
            return 1.0
        return float(
            betainc(self.alpha, self.shape_b, (z - self.low) / (self.high - self.low))
        )


@dataclass(frozen=True)
class Prior:
    grid: Grid
    joint: tuple[tuple[float, ...], ...]
    damage: DamageMarginal
    r: float

    def __post_init__(self):
        if not -1 <= finite(self.r, "copula r") <= 0:
            raise ValueError("Expected -1 <= r <= 0")
        rows = tuple(tuple(finite(x, "probability") for x in row) for row in self.joint)
        if len(rows) != len(self.grid.stiffness) or any(
            len(row) != len(self.grid.friction)
            or min(row) < 0
            or max(row) > 1
            or math.fsum(row) <= 0
            for row in rows
        ):
            raise ValueError("Expected positive stiffness masses and valid joint grid")
        if abs(math.fsum(x for row in rows for x in row) - 1) > 1e-14:
            raise ValueError("Joint probabilities must sum to one")
        object.__setattr__(self, "joint", rows)

    @property
    def masses(self) -> tuple[float, ...]:
        return tuple(math.fsum(row) for row in self.joint)

    def conditional(self, k: float, z: float) -> float:
        """P(D0 < z | K=k), integrating over a unit quantile within the K bin."""
        i = self.grid.stiffness.index(finite(k, "stiffness"))
        p = self.damage.cdf(z)
        if p == 0 or p == 1 or self.r == 0:
            return p
        a = self.masses
        lower = math.fsum(a[:i])
        upper_tail = math.fsum(a[i + 1 :])
        width = a[i]
        if self.r == -1:
            return max(0.0, min(1.0, (p - upper_tail) / width))
        threshold = ndtri(p)
        sigma = math.sqrt((1 - self.r) * (1 + self.r))

        def integrand(s):
            # Work from the near tail to avoid subtraction from one.
            left = lower + s * width
            right = upper_tail + (1 - s) * width
            t = ndtri(left) if left <= right else -ndtri(right)
            return float(ndtr((threshold - self.r * t) / sigma))

        split = threshold / self.r
        points = []
        for t in (
            split - 9 * sigma / abs(self.r),
            split,
            split + 9 * sigma / abs(self.r),
        ):
            u = (
                (ndtr(t) - lower) / width
                if t < 0
                else 1 - (ndtr(-t) - upper_tail) / width
            )
            if 0 < u < 1:
                points.append(float(u))
        value, error = quad(
            integrand, 0, 1, points=points, epsabs=2e-12, epsrel=2e-12, limit=200
        )
        if not math.isfinite(value) or error > 1e-9:
            raise ArithmeticError("Conditional CDF did not converge")
        return min(1.0, max(0.0, value))


@dataclass(frozen=True)
class Observation:
    geometry: Geometry
    position: tuple[float, float, float]
    orientation_wxyz: tuple[float, float, float, float]
    prior: Prior


@dataclass(frozen=True)
class Arrival:
    scenario: Scenario
    stiffness: float
    friction: float
    initial: WorkpieceState
    prior: Prior

    def observe(self) -> Observation:
        s = self.scenario
        return Observation(s.geometry, s.position, s.orientation_wxyz, self.prior)


def draw(prior: Prior, bank: BankSpec, start: int, count: int):
    """Vectorized draws with the same addressing as individual arrivals."""
    if (
        type(start) is not int
        or type(count) is not int
        or start < 0
        or count < 1
        or start + count > bank.count
    ):
        raise ValueError("Invalid incoming range")

    def uniforms(stream):
        bitgen = np.random.PCG64(
            np.random.SeedSequence(
                bank.seed, spawn_key=(3, NAMESPACES[bank.namespace], stream)
            )
        )
        bitgen.advance(start)
        return np.maximum(np.random.Generator(bitgen).random(count), 2.0**-54)

    uk, uf, noise = map(uniforms, (0, 1, 2))
    masses = prior.masses
    i = np.searchsorted(np.cumsum(masses)[:-1], uk, side="right")
    j = np.empty_like(i)
    for index, row in enumerate(prior.joint):
        mask = i == index
        j[mask] = np.searchsorted(
            np.cumsum(row)[:-1] / masses[index], uf[mask], side="right"
        )
    z = prior.r * ndtri(uk) + math.sqrt((1 - prior.r) * (1 + prior.r)) * ndtri(noise)
    d = prior.damage
    values = d.low + (d.high - d.low) * betaincinv(d.alpha, d.shape_b, ndtr(z))
    return (
        np.asarray(prior.grid.stiffness)[i],
        np.asarray(prior.grid.friction)[j],
        values,
    )


def arrival(prior: Prior, bank: BankSpec, index: int) -> Arrival:
    k, mu, d = draw(prior, bank, index, 1)
    return Arrival(
        bank.sample(index),
        float(k[0]),
        float(mu[0]),
        WorkpieceState(damage=float(d[0])),
        prior,
    )


@dataclass(frozen=True)
class Tiers:
    w0: float
    d1: float
    d2: float
    d3: float
    v2: float
    v3: float
    v4: float

    def __post_init__(self):
        positive(self.w0, "value")
        for x in (self.d1, self.d2, self.d3, self.v2, self.v3, self.v4):
            finite(x, "tier")
        if (
            not 0 < self.d1 < self.d2 < self.d3 <= 1
            or not 1 > self.v2 > self.v3 > self.v4 > 0
        ):
            raise ValueError("Invalid value tiers")

    def value(self, damage: float) -> float:
        if not 0 <= finite(damage, "damage") <= 1:
            raise ValueError("Damage outside [0,1]")
        if damage < self.d1:
            return self.w0
        if damage < self.d2:
            return self.w0 * self.v2
        if damage < self.d3:
            return self.w0 * self.v3
        return self.w0 * self.v4

    def expected(self, prior: Prior, k: float, exposure: float) -> float:
        """Marginalize initial damage at dimensionless A = beta Ln + eta Ls."""
        nonnegative(exposure, "exposure")

        def q(d):
            if d == 1:
                return prior.conditional(k, 1.0)
            log_survival = math.log1p(-d) + exposure
            threshold = 0.0 if log_survival >= 0 else -math.expm1(log_survival)
            return prior.conditional(k, threshold)

        return self.w0 * min(
            1.0,
            self.v4
            + (1 - self.v2) * q(self.d1)
            + (self.v2 - self.v3) * q(self.d2)
            + (self.v3 - self.v4) * q(self.d3),
        )

    def samples(self, prior: Prior, k: float, intervals: int):
        """Linear interpolation through the final finite cutoff. No online integration."""
        if type(intervals) is not int or intervals < 1:
            raise ValueError("Invalid interval count")
        end = -math.log1p(-(self.d3 if self.d3 < 1 else self.d2))
        axis = np.linspace(0, end, intervals + 1)
        values = np.array([self.expected(prior, k, float(a)) for a in axis])

        return axis, values

    def precompute(self, prior: Prior, k: float, intervals: int):
        axis, values = self.samples(prior, k, intervals)

        def lookup(exposure: float) -> float:
            nonnegative(exposure, "exposure")
            return float(np.interp(exposure, axis, values))

        return lookup


@dataclass(frozen=True)
class ValueTable:
    """One interpolant per stiffness, bound to a population and value schedule."""

    prior: Prior
    tiers: Tiers
    intervals: int
    rows: tuple[Callable[[float], float], ...] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self):
        object.__setattr__(
            self,
            "rows",
            tuple(
                self.tiers.precompute(self.prior, k, self.intervals)
                for k in self.prior.grid.stiffness
            ),
        )
