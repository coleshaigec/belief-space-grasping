"""Renewal accounting and joint empirical terminal payoffs, independent of physics."""

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum

from adaptive_grasping.incoming import Prior, Tiers, ValueTable
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    WorkpieceState,
    advance_exposure,
    finite,
    nonnegative,
    positive,
)


class Outcome(Enum):
    DIVERT = "voluntary diversion"
    SUCCESS = "delivery"
    FAILED = "failed pickup"
    DROP = "unintended drop"


@dataclass(frozen=True)
class Terminal:
    outcome: Outcome
    incremental_normal_exposure: float
    incremental_abrasion_exposure: float
    terminal_duration: float

    def __post_init__(self):
        if not isinstance(self.outcome, Outcome):
            raise TypeError("Invalid physical outcome")
        nonnegative(self.incremental_normal_exposure, "normal seconds")
        nonnegative(self.incremental_abrasion_exposure, "abrasion joules")
        nonnegative(self.terminal_duration, "terminal seconds")
        if self.outcome is Outcome.DIVERT and (
            self.incremental_normal_exposure or self.incremental_abrasion_exposure
        ):
            raise ValueError("Voluntary diversion values the current product")


def _cost(outcome: Outcome, cost: float) -> float:
    return cost if outcome in (Outcome.DIVERT, Outcome.FAILED) else 0.0


@dataclass(frozen=True)
class FinalQuality:
    """Only terminal quantities measured or implied by the accounting records."""

    damage: float
    normal_exposure: float
    abrasion_exposure: float

    def __post_init__(self):
        if not 0 <= finite(self.damage, "damage") <= 1:
            raise ValueError("Invalid final damage")
        nonnegative(self.normal_exposure, "normal seconds")
        nonnegative(self.abrasion_exposure, "abrasion joules")


@dataclass(frozen=True)
class Cycle:
    terminal: Terminal
    residual: float
    diversion_cost: float
    overhead: float
    probes: tuple[float, ...]
    final: FinalQuality | None = None
    tiers: Tiers | None = None
    drop_cost: float = 0.0

    def __post_init__(self):
        if not isinstance(self.terminal, Terminal):
            raise TypeError("Expected valid terminal record")
        positive(self.residual, "residual value")
        if self.terminal.outcome is Outcome.DROP and (
            self.final is None or self.final.damage != 1
        ):
            raise ValueError("Use realize for a full-damage drop")
        if self.final is not None and (
            self.tiers is None or self.residual != self.tiers.value(self.final.damage)
        ):
            raise ValueError("Inconsistent realized grade")
        nonnegative(self.drop_cost, "drop cost")
        nonnegative(self.diversion_cost, "diversion cost")
        nonnegative(self.overhead, "common overhead")
        object.__setattr__(self, "probes", tuple(self.probes))
        for t in self.probes:
            nonnegative(t, "probe seconds")
        positive(self.duration, "cycle seconds")

    @property
    def duration(self):
        return math.fsum((self.overhead, *self.probes, self.terminal.terminal_duration))

    @property
    def gross(self):
        return self.residual

    @property
    def cost(self):
        if self.terminal.outcome is Outcome.DROP:
            return self.drop_cost
        return _cost(self.terminal.outcome, self.diversion_cost)

    @property
    def reward(self):
        return self.gross - self.cost


def realize(
    terminal: Terminal,
    current: WorkpieceState,
    parameters: ConstitutiveParameters,
    tiers: Tiers,
    cost: float,
    overhead: float,
    probes: tuple[float, ...],
    drop_cost: float = 0.0,
) -> Cycle:
    """Environment accounting only. Retain actual exposures even for salvage."""
    if not isinstance(terminal, Terminal):
        raise TypeError("Expected valid terminal record")
    normal = terminal.incremental_normal_exposure
    abrasion = terminal.incremental_abrasion_exposure
    if terminal.outcome is Outcome.DROP:
        damage = 1.0
    else:
        damage = advance_exposure(
            current, parameters, normal=normal, abrasion=abrasion
        ).damage
        if current.damage < 1 and damage == 1:
            damage = math.nextafter(1.0, 0.0)
    final = FinalQuality(
        damage, current.normal_exposure + normal, current.abrasion_exposure + abrasion
    )
    return Cycle(
        terminal,
        tiers.value(final.damage),
        cost,
        overhead,
        probes,
        final,
        tiers,
        drop_cost,
    )


@dataclass(frozen=True)
class Summary:
    gross: float
    cost: float
    reward: float
    seconds: float
    counts: Mapping[Outcome, int]
    probes: int
    probe_seconds: float

    @property
    def rate(self):
        return self.reward / self.seconds


def summarize(cycles: Iterable[Cycle]) -> Summary:
    rows = tuple(cycles)
    if not rows:
        raise ValueError("Empty renewal sample")
    return Summary(
        math.fsum(c.gross for c in rows),
        math.fsum(c.cost for c in rows),
        math.fsum(c.reward for c in rows),
        math.fsum(c.duration for c in rows),
        Counter(c.terminal.outcome for c in rows),
        sum(len(c.probes) for c in rows),
        math.fsum(t for c in rows for t in c.probes),
    )


def divert_all(
    values: Iterable[float], cost: float, overhead: float, duration: float
) -> Summary:
    record = Terminal(Outcome.DIVERT, 0, 0, duration)
    return summarize(Cycle(record, v, cost, overhead, ()) for v in values)


Key = tuple[float, float]


def expected_terminal(
    belief: Mapping[Key, float],
    samples: Mapping[Key, Sequence[Terminal]],
    current: Mapping[Key, float],
    tiers: Tiers,
    *,
    beta: float,
    eta: float,
    cost: float,
    prior: Prior | None,
    known_initial: float | None = None,
    table: ValueTable | None = None,
    drop_cost: float = 0.0,
) -> tuple[float, float]:
    """Return mean reward and terminal seconds. Current holds dimensionless A by (K,mu).

    Known initial damage is reserved for deterministic mathematical fixtures.
    Supply records for one action. Uniform empirical weights within each hypothesis.
    """
    for x in (beta, eta, cost):
        nonnegative(x, "economic or damage coefficient")
    if (known_initial is None) == (prior is None):
        raise ValueError("Provide exactly one initial quality model")
    if table is not None and (table.prior != prior or table.tiers != tiers):
        raise ValueError("Incompatible residual table")
    nonnegative(drop_cost, "drop cost")
    if known_initial is not None:
        tiers.value(known_initial)
    if abs(math.fsum(finite(p, "belief") for p in belief.values()) - 1) > 1e-12:
        raise ValueError("Belief must sum to one")
    rewards = []
    times = []
    voluntary = None
    for key, p in belief.items():
        k, mu = key
        positive(k, "stiffness")
        nonnegative(mu, "friction")
        nonnegative(p, "belief")
        if prior and (k not in prior.grid.stiffness or mu not in prior.grid.friction):
            raise ValueError("Off-grid belief")
        if p == 0:
            continue
        rows = samples.get(key)
        if not rows or key not in current:
            raise ValueError("Missing conditional evidence")
        nonnegative(current[key], "current exposure")
        for row in rows:
            if not isinstance(row, Terminal):
                raise TypeError("Invalid empirical record")
            divert = row.outcome is Outcome.DIVERT
            if voluntary is not None and voluntary != divert:
                raise ValueError("Mixed voluntary and commitment actions")
            voluntary = divert
            if row.outcome is Outcome.DROP:
                rewards.append(p * (tiers.value(1) - drop_cost) / len(rows))
                times.append(p * row.terminal_duration / len(rows))
                continue
            a = (
                current[key]
                + beta * row.incremental_normal_exposure
                + eta * row.incremental_abrasion_exposure
            )
            finite(a, "exposure")
            if prior is not None:
                value = (
                    tiers.expected(prior, k, a)
                    if table is None
                    else table.rows[prior.grid.stiffness.index(k)](a)
                )
            else:
                assert known_initial is not None
                # D < 1 for finite exposure whenever D0 < 1, even if exp underflows.
                damage = known_initial + (1 - known_initial) * (-math.expm1(-a))
                if known_initial < 1 and damage >= 1:
                    damage = math.nextafter(1.0, 0.0)
                value = tiers.value(damage)
            reward = value - _cost(row.outcome, cost)
            rewards.append(p * reward / len(rows))
            times.append(p * row.terminal_duration / len(rows))
    return math.fsum(rewards), math.fsum(times)
