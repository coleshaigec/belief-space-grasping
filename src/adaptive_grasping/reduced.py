"""Synthetic regenerative plant and independently configurable processed-feature model.

Policy-facing data are Observation, Reading and Information only. Station is private
to the experiment runner. No simulator, transport law or optimization dependency.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from adaptive_grasping.decision import Grasp
from adaptive_grasping.economics import Cycle, Outcome, Terminal, realize
from adaptive_grasping.incoming import Observation, Prior, Tiers, arrival
from adaptive_grasping.information import (
    Information,
    Prediction,
    Probe,
    ProbeKind,
    Segment,
    keys,
    transition,
)
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
    advance_exposure,
    finite,
    nonnegative,
    positive,
    symmetric_sliding_work,
)
from adaptive_grasping.scenarios import NAMESPACES, BankSpec, Geometry, Population
from adaptive_grasping.transport import Transport


def sliding_work(
    mu: float, left: float, right: float, slip_left: float, slip_right: float
) -> float:
    """One piecewise constant interval. Distances are actual relative path lengths."""
    if left == right and slip_left == slip_right:
        return symmetric_sliding_work(mu, left, slip_left)
    for value in (mu, left, right, slip_left, slip_right):
        nonnegative(value, "sliding input")
    return finite(mu * (left * slip_left + right * slip_right), "work")


@dataclass(frozen=True)
class Gaussian:
    covariance: tuple[tuple[float, ...], ...]
    factor: NDArray[np.float64] = field(init=False, repr=False, compare=False)
    offset: float = field(init=False, repr=False)

    def __post_init__(self):
        c = np.asarray(self.covariance, dtype=float)
        if (
            c.shape not in ((1, 1), (2, 2))
            or not np.isfinite(c).all()
            or not np.array_equal(c, c.T)
        ):
            raise ValueError("Expected finite symmetric feature covariance")
        try:
            factor = np.linalg.cholesky(c)
        except np.linalg.LinAlgError as error:
            raise ValueError("Covariance must be positive definite") from error
        object.__setattr__(self, "covariance", tuple(tuple(row) for row in c))
        object.__setattr__(
            self, "factor", np.frombuffer(factor.tobytes()).reshape(c.shape)
        )
        object.__setattr__(
            self,
            "offset",
            float(
                -len(c) * math.log(2 * math.pi) / 2 - np.log(factor.diagonal()).sum()
            ),
        )

    def sample(
        self, mean: tuple[float, ...], rng: np.random.Generator
    ) -> tuple[float, ...]:
        if len(mean) != len(self.factor) or not np.isfinite(mean).all():
            raise ValueError("Invalid feature mean")
        return tuple(mean + self.factor @ rng.standard_normal(len(mean)))

    def logpdf(self, y: tuple[float, ...], means: NDArray[np.float64]):
        size = len(self.factor)
        if (
            np.shape(y) != (size,)
            or means.shape[-1:] != (size,)
            or not np.isfinite(y).all()
            or not np.isfinite(means).all()
        ):
            raise ValueError("Feature dimension or value mismatch")
        z = np.linalg.solve(self.factor, (np.asarray(y) - means).reshape(-1, size).T)
        return (self.offset - 0.5 * (z * z).sum(axis=0)).reshape(means.shape[:-1])


@dataclass(frozen=True)
class Reading:
    features: tuple[float, ...]
    seconds: float


@dataclass(frozen=True)
class Protocol:
    """Sample at end of a prescribed active hold, then freely recover."""

    hold: float
    recovery: float
    relative_slide: float
    noise: Gaussian
    approach: float = 0.0

    def __post_init__(self):
        nonnegative(self.approach, "unloaded approach")
        positive(self.hold, "loaded seconds")
        nonnegative(self.recovery, "unloaded seconds")
        nonnegative(self.relative_slide, "relative sliding distance")

    @property
    def seconds(self):
        return self.approach + self.hold + self.recovery


@dataclass(frozen=True)
class Model:
    params: ConstitutiveParameters
    normal: Protocol
    traction: Protocol

    def __post_init__(self):
        if (
            self.normal.relative_slide
            or len(self.normal.noise.factor) != 1
            or len(self.traction.noise.factor) != 2
            or not self.traction.relative_slide
        ):
            raise ValueError("Expected sticking normal and sliding traction fixtures")

    def protocol(self, a: Probe):
        if not isinstance(a, Probe):
            raise TypeError("Expected a probe")
        return self.normal if a.kind is ProbeKind.NORMAL else self.traction

    def features(self, a: Probe, mu: float, compression: float):
        return (
            (compression,)
            if a.kind is ProbeKind.NORMAL
            else (compression, 2 * mu * a.force)
        )

    def work(self, a: Probe, mu: float):
        return symmetric_sliding_work(mu, a.force, self.protocol(a).relative_slide)

    def actual(
        self, state: WorkpieceState, k: float, mu: float, diameter: float, a: Probe
    ):
        """Plant side. Do not expose this response or mean to the controller."""
        p = self.protocol(a)
        sls = KelvinSLS(k, diameter, self.params)
        response = sls.at_force(sls.recover(state, p.approach), a.force, p.hold)
        loaded = advance_exposure(
            response.state, self.params, abrasion=self.work(a, mu)
        )
        return sls.recover(loaded, p.recovery), self.features(
            a, mu, response.nominal_compression
        )

    def predict(self, s: Information, a: Probe):
        """Public prior axes and reduced predictions only. Jaw closure along y."""
        return self.predict_from(s.observed, s.prediction, a)

    def predict_from(self, observed: Observation, prediction: Prediction, a: Probe):
        grid = prediction.grid
        if grid != observed.prior.grid:
            raise ValueError("Incompatible prediction")
        p = self.protocol(a)
        diameter = 2 * observed.geometry.b
        history = {
            key: (
                Segment(0, p.approach, 0),
                Segment(a.force, p.hold, self.work(a, key[1])),
            )
            for key in keys(grid)
        }
        loaded = prediction.propagate(
            history, p.approach + p.hold, diameter, self.params
        )
        means = np.array(
            [
                [
                    self.features(a, mu, a.force / k + loaded.x[i, j])
                    for j, mu in enumerate(grid.friction)
                ]
                for i, k in enumerate(grid.stiffness)
            ]
        )
        free = {key: (Segment(0, p.recovery, 0),) for key in keys(grid)}
        return means, loaded.propagate(free, p.recovery, diameter, self.params)

    def update(self, s: Information, a: Probe, y: Reading):
        p = self.protocol(a)
        if y.seconds != p.seconds or not s.remaining:
            raise ValueError("Incompatible duration or exhausted budget")
        means, prediction = self.predict(s, a)
        ell = p.noise.logpdf(y.features, means)
        return transition(
            s,
            a,
            y.features,
            y.seconds,
            lambda *_: (s.belief.grid, ell),
            lambda *_: prediction,
        )


type Kernel = Callable[
    [float, float, Grasp, float, Geometry, np.random.Generator], Terminal
]


class Station:
    """One regenerative cycle. The runner owns this object, including hidden truth."""

    def __init__(
        self,
        prior: Prior,
        bank: BankSpec,
        index: int,
        model: Model,
        tiers: Tiers,
        cost: float,
        overhead: float,
        budget: int,
        *,
        transport: Transport | None = None,
        noncontact: float = 0.0,
        drop_cost: float = 0.0,
    ):
        if bank.namespace != "evaluation" or (transport is None and not bank.synthetic):
            raise ValueError("Requires evaluation bank and compatible evidence")
        if transport is not None and (
            transport.grid != prior.grid
            or bank.synthetic != (transport.source == "synthetic")
            or (
                isinstance(transport.geometry, Population)
                and transport.geometry != bank.population
            )
            or not transport.accepts(bank.sample(index).geometry)
        ):
            raise ValueError("Incompatible terminal evidence")
        self.transport = transport
        if type(budget) is not int or budget < 0:
            raise ValueError("Invalid probe budget")
        nonnegative(cost, "diversion cost")
        nonnegative(overhead, "overhead")
        self.item = arrival(prior, bank, index)
        self.state = self.item.initial
        self.model = model
        self.tiers = tiers
        nonnegative(drop_cost, "drop cost")
        self.drop_cost = drop_cost
        self.cost = cost
        self.overhead = overhead
        self.budget = budget
        nonnegative(noncontact, "noncontact")
        self.noncontact = noncontact
        self.durations: list[float] = []
        self.readings: list[Reading] = []
        self.closed = False
        self.seed = bank.seed
        self.address = (4, NAMESPACES[bank.namespace], index)

    def observe(self):
        return self.item.observe()

    def rng(self, stream: int, ordinal: int):
        return np.random.default_rng(
            np.random.SeedSequence(
                self.seed, spawn_key=(*self.address, stream, ordinal)
            )
        )

    def probe(self, a: Probe) -> Reading:
        if self.closed or len(self.durations) >= self.budget:
            raise ValueError("Probe unavailable")
        p = self.model.protocol(a)
        nxt, mean = self.model.actual(
            self.state,
            self.item.stiffness,
            self.item.friction,
            2 * self.observe().geometry.b,
            a,
        )
        features = p.noise.sample(mean, self.rng(0, len(self.durations)))
        self.state = nxt
        self.durations.append(p.seconds + self.noncontact)
        reading = Reading(features, p.seconds)
        self.readings.append(reading)
        return reading

    def _finish(self, t: Terminal) -> Cycle:
        self.closed = True
        return realize(
            t,
            self.state,
            self.model.params,
            self.tiers,
            self.cost,
            self.overhead,
            tuple(self.durations),
            self.drop_cost,
        )

    def divert(self, seconds: float) -> Cycle:
        if self.closed:
            raise ValueError("Cycle closed")
        return self._finish(Terminal(Outcome.DIVERT, 0, 0, seconds))

    def grasp(self, a: Grasp, kernel: Kernel | None = None) -> Cycle:
        if self.closed or not isinstance(a, Grasp):
            raise ValueError("Grasp unavailable")
        if self.transport is not None:
            if kernel is not None:
                raise ValueError("Cannot override bound transport")
            kernel = self.transport.sample
        if kernel is None:
            raise ValueError("Missing kernel")
        self.closed = True
        record = kernel(
            self.item.stiffness,
            self.item.friction,
            a,
            self.state.x,
            self.observe().geometry,
            self.rng(1, 0),
        )
        if not isinstance(record, Terminal) or record.outcome is Outcome.DIVERT:
            raise ValueError("Invalid commitment record")
        return self._finish(record)
