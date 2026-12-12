"""Controller predictions only. No Arrival, realized damage, plant memory or random seeds."""

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum
from itertools import product

import numpy as np
from numpy.typing import ArrayLike, NDArray

from adaptive_grasping.characterization import Grid
from adaptive_grasping.incoming import Observation
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
    nonnegative,
    positive,
)

type Matrix = NDArray[np.float64]
type Key = tuple[float, float]


def keys(grid: Grid):
    return product(grid.stiffness, grid.friction)


def _matrix(grid: Grid, values: ArrayLike, *, log=False) -> Matrix:
    a = np.asarray(values)
    if a.shape != grid.shape[:2] or a.dtype.kind not in "iuf":
        raise ValueError("Expected numeric stiffness by friction matrix")
    if log:
        if np.any(np.isnan(a) | np.isposinf(a)):
            raise ValueError("Invalid log weight")
    elif not np.isfinite(a).all() or np.any(a < 0):
        raise ValueError("Expected finite nonnegative entries")
    # Immutable bytes backing also prevents re-enabling the writable flag.
    return np.frombuffer(a.astype(float, copy=False).tobytes(), dtype=float).reshape(
        a.shape
    )


class ImpossibleObservation(ValueError):
    """Zero predictive mass on all supported hypotheses."""


@dataclass(frozen=True, eq=False)
class Belief:
    grid: Grid
    log_mass: Matrix

    def __post_init__(self):
        a = _matrix(self.grid, self.log_mass, log=True)
        if abs(float(np.logaddexp.reduce(a, axis=None))) > 1e-12:
            raise ValueError("Expected normalized log masses")
        object.__setattr__(self, "log_mass", a)

    @classmethod
    def from_probabilities(cls, grid: Grid, probabilities: ArrayLike):
        p = _matrix(grid, probabilities)
        if abs(float(p.sum()) - 1) > 1e-12:
            raise ValueError("Expected total probability one")
        with np.errstate(divide="ignore"):
            return cls(grid, np.log(p))

    @property
    def probabilities(self) -> Matrix:
        return np.exp(self.log_mass)

    def update(self, grid: Grid, log_likelihood: ArrayLike):
        if grid != self.grid:
            raise ValueError("Likelihood grid mismatch")
        ell = _matrix(grid, log_likelihood, log=True)
        supported = np.isfinite(self.log_mass) & np.isfinite(ell)
        if not supported.any():
            raise ImpossibleObservation("Observation has zero predictive probability")
        # Shift on supported cells before addition to preserve prior odds at large offsets.
        with np.errstate(over="ignore"):
            joint = self.log_mass + (
                np.where(supported, ell, -np.inf) - ell[supported].max()
            )
        joint -= joint.max()
        return Belief(grid, joint - np.logaddexp.reduce(joint, axis=None))


@dataclass(frozen=True)
class Segment:
    force: float
    duration: float
    abrasion: float

    def __post_init__(self):
        nonnegative(self.force, "normal force")
        nonnegative(self.duration, "seconds")
        nonnegative(self.abrasion, "abrasion increment")


type History = Mapping[Key, tuple[Segment, ...]]


@dataclass(frozen=True, eq=False)
class Prediction:
    grid: Grid
    x: Matrix
    normal: Matrix
    abrasion: Matrix

    def __post_init__(self):
        for field in ("x", "normal", "abrasion"):
            object.__setattr__(self, field, _matrix(self.grid, getattr(self, field)))

    def exposure(self, parameters: ConstitutiveParameters) -> Matrix:
        return parameters.beta * self.normal + parameters.eta * self.abrasion

    def propagate(
        self,
        history: History,
        duration: float,
        diameter: float,
        parameters: ConstitutiveParameters,
    ):
        nonnegative(duration, "action duration")
        positive(diameter, "unloaded diameter")
        if set(history) != set(keys(self.grid)):
            raise ValueError("Loading history grid mismatch")
        x, ln, ls = (a.copy() for a in (self.x, self.normal, self.abrasion))
        for i, k in enumerate(self.grid.stiffness):
            model = KelvinSLS(k, diameter, parameters)
            # Row-local only. Abrasion never feeds back into the normal law.
            cache = {}
            for j, mu in enumerate(self.grid.friction):
                segments = history[k, mu]
                if not math.isclose(
                    math.fsum(s.duration for s in segments),
                    duration,
                    abs_tol=1e-12,
                    rel_tol=0,
                ):
                    raise ValueError("Loading history duration mismatch")
                signature = (
                    x[i, j],
                    ln[i, j],
                    tuple((s.force, s.duration) for s in segments),
                )
                if signature not in cache:
                    # Temporary damage field is discarded. Only x and exposures propagate.
                    state = WorkpieceState(x[i, j], normal_exposure=ln[i, j])
                    for s in segments:
                        state = (
                            model.at_force(state, s.force, s.duration).state
                            if s.force
                            else model.recover(state, s.duration)
                        )
                    cache[signature] = state
                state = cache[signature]
                x[i, j], ln[i, j] = state.x, state.normal_exposure
                ls[i, j] += math.fsum(s.abrasion for s in segments)
        return Prediction(self.grid, x, ln, ls)


@dataclass(frozen=True, eq=False)
class Information:
    observed: Observation
    belief: Belief
    prediction: Prediction
    remaining: int

    def __post_init__(self):
        if type(self.observed) is not Observation:
            raise TypeError("Pass only Arrival.observe()")
        if type(self.remaining) is not int or self.remaining < 0:
            raise ValueError("Expected finite nonnegative integer budget")
        if (
            self.observed.prior.grid != self.belief.grid
            or self.prediction.grid != self.belief.grid
        ):
            raise ValueError("Incompatible mechanical grids")
        if np.any(
            np.isfinite(self.belief.log_mass)
            & (np.asarray(self.observed.prior.joint) == 0)
        ):
            raise ValueError("Belief outside incoming support")

    @classmethod
    def initial(cls, observed: Observation, budget: int):
        if type(observed) is not Observation:
            raise TypeError("Pass only Arrival.observe()")
        prior = observed.prior
        zeros = np.zeros(prior.grid.shape[:2])
        return cls(
            observed,
            Belief.from_probabilities(prior.grid, prior.joint),
            Prediction(prior.grid, zeros, zeros, zeros),
            budget,
        )


class ProbeKind(Enum):
    NORMAL = "normal"
    TRACTION = "supported traction"


@dataclass(frozen=True)
class Probe:
    kind: ProbeKind
    force: float

    def __post_init__(self):
        if not isinstance(self.kind, ProbeKind):
            raise TypeError("Unknown probe family")
        positive(self.force, "probe force")


type Likelihood[Y] = Callable[[Information, Probe, Y, float], tuple[Grid, ArrayLike]]
type Propagation[Y] = Callable[[Information, Probe, Y, float], Prediction]


def transition[Y](
    state: Information,
    action: Probe,
    y: Y,
    h: float,
    likelihood: Likelihood[Y],
    propagate: Propagation[Y],
) -> Information:
    """Both callbacks see the predecessor, command, processed observation and elapsed seconds."""
    if not isinstance(action, Probe) or state.remaining == 0:
        raise ValueError("Probe unavailable")
    nonnegative(h, "probe seconds")
    posterior = state.belief.update(*likelihood(state, action, y, h))
    predicted = propagate(state, action, y, h)
    old = state.prediction
    if (
        predicted.grid != old.grid
        or (predicted.normal < old.normal).any()
        or (predicted.abrasion < old.abrasion).any()
    ):
        raise ValueError("Incompatible or decreasing exposure")
    return Information(state.observed, posterior, predicted, state.remaining - 1)
