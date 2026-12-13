"""Finite-depth direct lookahead. Hypothetical cells only, actual readings stay continuous."""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import brentq
from scipy.special import ndtr

from adaptive_grasping.decision import Grasp, Pricing
from adaptive_grasping.economics import Outcome
from adaptive_grasping.incoming import Prior
from adaptive_grasping.information import Information, Prediction, Probe, keys
from adaptive_grasping.mechanics import finite, nonnegative
from adaptive_grasping.reduced import Gaussian, Model, Station
from adaptive_grasping.transport import Transport

type Array = NDArray[np.float64]
type Cuts = tuple[tuple[float, ...], ...]
type Action = Probe | Grasp | Outcome


def cells(means: Array, noise: Gaussian, cuts: Cuts) -> Array:
    """Cut y1 and (for traction) y2 - L21/L11*y1. Return cell × hypothesis."""
    L = noise.factor
    if len(cuts) != len(L) or means.shape[-1] != len(L) or not np.isfinite(means).all():
        raise ValueError("Feature mismatch")
    m = means.reshape(-1, len(L))
    masses = np.ones((1, len(m)))
    for i, bounds in enumerate(cuts):
        if not np.isfinite(bounds).all() or np.any(np.diff(bounds) <= 0):
            raise ValueError("Cuts must be finite and increasing")
        u = m[:, i] if i == 0 else m[:, 1] - L[1, 0] / L[0, 0] * m[:, 0]
        edges = np.array((-math.inf, *bounds, math.inf))
        with np.errstate(over="ignore"):
            z = (edges[:, None] - u) / L[i, i]
        lo, hi = z[:-1], z[1:]
        p = np.where(lo > 0, ndtr(-lo) - ndtr(-hi), ndtr(hi) - ndtr(lo))
        masses = (masses[:, None, :] * p).reshape(-1, len(m))
    validate_cells(masses, len(m))
    return masses


def validate_cells(L: Array, n: int):
    if (
        L.ndim != 2
        or L.shape[1] != n
        or (L < 0).any()
        or not np.allclose(L.sum(0), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid conditional partition")


def posteriors(b: Array, L: Array):
    """Return original positive cell indices, predictive masses and normalized rows."""
    validate_cells(L, len(b))
    joint = L * b
    mass = joint.sum(1)
    idx = np.flatnonzero(mass > 0)
    return idx, mass[idx], joint[idx] / mass[idx, None]


@dataclass(frozen=True)
class Vectors:
    reward: Array
    seconds: Array

    def __post_init__(self):
        if (
            self.reward.ndim != 2
            or not self.reward.size
            or self.reward.shape != self.seconds.shape
            or not np.isfinite(self.reward).all()
            or not np.isfinite(self.seconds).all()
            or np.any(self.seconds < 0)
        ):
            raise ValueError("Invalid terminal vectors")

    def utility(self, rho: float):
        return self.reward - finite(rho, "rate") * self.seconds


def terminal_rate(
    population: Sequence[tuple[float, Array, Vectors]], overhead: float
) -> float:
    """One common terminal-only opportunity cost for normalized observable weights."""
    nonnegative(overhead, "overhead")
    choices = []
    for weight, b, v in population:
        nonnegative(weight, "weight")
        if (
            b.shape != (v.reward.shape[1],)
            or np.any(b < 0)
            or not abs(b.sum() - 1) <= 1e-12
        ):
            raise ValueError("Invalid arrival belief")
        times = v.seconds @ b + overhead
        if np.any(times <= 0):
            raise ValueError("Positive expected cycle duration required")
        choices.append((weight, v.reward @ b, times))
    if abs(math.fsum(w for w, _, _ in choices) - 1) > 1e-12:
        raise ValueError("Arrival weights must sum to one")
    bound = max(float(np.max(abs(r / t))) for _, r, t in choices) + 1
    if not math.isfinite(bound):
        raise ValueError("Nonfinite rate bound")
    root = brentq(
        lambda x: math.fsum(w * float(np.max(r - x * t)) for w, r, t in choices),
        -bound,
        bound,
        xtol=1e-13,
    )
    if isinstance(root, tuple):
        raise TypeError("Unexpected root result")
    return float(root)


class TerminalModel:
    """Compile the joint rows once. First axis is action, last axis is empirical row."""

    def __init__(
        self,
        prior: Prior,
        pricing: Pricing,
        transport: Transport,
        diversion: float,
        intervals: int,
    ):
        nonnegative(diversion, "diversion duration")
        if transport.grid != prior.grid or pricing.table is not None:
            raise ValueError("Supply compatible prior and untabulated pricing")
        self.prior, self.pricing, self.transport = prior, pricing, transport
        self.actions = (Outcome.DIVERT, *(e.action for e in transport.actions))
        self.tables = [
            pricing.tiers.samples(prior, k, intervals) for k in prior.grid.stiffness
        ]
        rows = [
            [[r for r in e.records[key]] for key in keys(prior.grid)]
            for e in transport.actions
        ]

        def field(fn):
            return np.array(
                [[[fn(r) for r in group] for group in action] for action in rows]
            )

        p = pricing.parameters
        self.increment = field(
            lambda r: (
                p.beta * r.incremental_normal_exposure
                + p.eta * r.incremental_abrasion_exposure
            )
        )
        self.drop = field(lambda r: r.outcome is Outcome.DROP)
        self.cost = field(lambda r: r.outcome is Outcome.FAILED) * pricing.cost
        self.seconds = np.vstack(
            (
                np.full(self.increment.shape[1], diversion),
                field(lambda r: r.terminal_duration).mean(2),
            )
        )
        self.seconds.setflags(write=False)

    def __call__(self, prediction: Prediction) -> Vectors:
        if prediction.grid != self.prior.grid:
            raise ValueError("Prediction grid mismatch")
        a = prediction.exposure(self.pricing.parameters).ravel()
        # One interpolation call per stiffness for all actions, frictions and rows.
        exposure = np.concatenate(
            (
                a[:, None],
                (self.increment + a[None, :, None])
                .transpose(1, 0, 2)
                .reshape(len(a), -1),
            ),
            axis=1,
        )
        values = np.vstack(
            [
                np.interp(block, x, y)
                for block, (x, y) in zip(
                    np.split(exposure, len(self.tables)), self.tables, strict=True
                )
            ]
        )
        gross = (
            values[:, 1:].reshape(len(a), len(self.actions) - 1, -1).transpose(1, 0, 2)
        )
        rewards = np.where(self.drop, self.pricing.tiers.value(1.0), gross) - self.cost
        return Vectors(
            np.vstack((values[:, 0] - self.pricing.cost, rewards.mean(2))), self.seconds
        )


@dataclass(frozen=True)
class Branch[S]:
    likelihood: Array
    seconds: float
    successors: tuple[S, ...]  # One shared state or one state per cell.


def scores[S](
    beliefs: Array,
    state: S,
    depth: int,
    rho: float,
    leaf: Callable[[S], Vectors],
    probes: Sequence[Probe],
    expand: Callable[[S, Probe], Branch[S]],
) -> Array:
    """Batched homogeneous backup. Each row can carry unnormalized path mass."""
    if type(depth) is not int or depth < 0:
        raise ValueError("Invalid lookahead depth")
    terminal = beliefs @ leaf(state).utility(rho).T
    if not depth or not probes:
        return terminal
    alternatives = [terminal]
    for action in probes:
        step = expand(state, action)
        nonnegative(step.seconds, "probe seconds")
        L = step.likelihood
        validate_cells(L, beliefs.shape[1])
        joint = beliefs[:, None, :] * L
        if len(step.successors) == 1:
            flat = joint.reshape(-1, L.shape[1])
            live = flat.sum(1) > 0
            values = np.zeros(len(flat))
            values[live] = scores(
                flat[live], step.successors[0], depth - 1, rho, leaf, probes, expand
            ).max(1)
            expected = values.reshape(len(beliefs), -1).sum(1)
        else:
            expected = np.zeros(len(beliefs))
            for child, weights in zip(
                step.successors, joint.transpose(1, 0, 2), strict=True
            ):
                live = weights.sum(1) > 0
                if live.any():
                    expected[live] += scores(
                        weights[live], child, depth - 1, rho, leaf, probes, expand
                    ).max(1)
        alternatives.append((expected - rho * step.seconds * beliefs.sum(1))[:, None])
    return np.hstack(alternatives)


@dataclass(frozen=True)
class Controller:
    model: Model
    terminal: TerminalModel
    probes: tuple[Probe, ...]
    partitions: dict[Probe, Cuts]
    depth: int
    rho: float

    def decide(self, s: Information) -> tuple[Action, Array]:
        if (
            s.observed.prior != self.terminal.prior
            or not self.terminal.transport.accepts(s.observed.geometry)
        ):
            raise ValueError("Incompatible arrival")
        if type(self.depth) is not int or self.depth < 0:
            raise ValueError("Invalid depth")

        def expand(pred: Prediction, a: Probe):
            means, nxt = self.model.predict_from(s.observed, pred, a)
            protocol = self.model.protocol(a)
            return Branch(
                cells(means, protocol.noise, self.partitions[a]),
                protocol.seconds,
                (nxt,),
            )

        q = scores(
            s.belief.probabilities.reshape(1, -1),
            s.prediction,
            min(self.depth, s.remaining),
            self.rho,
            self.terminal,
            self.probes,
            expand,
        )[0]
        if not np.isfinite(q).all():
            raise ArithmeticError("Invalid economic score")
        index = int(np.flatnonzero(q >= q.max() - 1e-12)[0])
        return (*self.terminal.actions, *self.probes)[index], q


def execute(env: Station, policy: Controller):
    """Experiment runner. Only public information crosses into decide/update."""
    if (
        env.transport is None
        or env.transport.source != policy.terminal.transport.source
    ):
        raise ValueError("Planner and environment require matching evidence classes")
    state = Information.initial(env.observe(), env.budget)
    actions = []
    while True:
        a, _ = policy.decide(state)
        actions.append(a)
        if isinstance(a, Probe):
            state = policy.model.update(state, a, env.probe(a))
        elif isinstance(a, Grasp):
            return env.grasp(a), actions, state
        else:
            return env.divert(float(policy.terminal.seconds[0, 0])), actions, state
