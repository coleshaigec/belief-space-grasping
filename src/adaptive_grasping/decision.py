"""Reward-rate interfaces without a policy solver, physical simulator or sensor assumptions."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from adaptive_grasping.characterization import Grid
from adaptive_grasping.economics import Outcome, Terminal, expected_terminal
from adaptive_grasping.incoming import Tiers, ValueTable
from adaptive_grasping.information import Information, Key, Probe, keys
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    finite,
    nonnegative,
    positive,
)


@dataclass(frozen=True)
class Grasp:
    force: float

    def __post_init__(self):
        positive(self.force, "grasp force")


@dataclass(frozen=True)
class Evidence:
    grid: Grid
    action: Grasp
    compatibility: str
    bank_id: str
    synthetic: bool
    records: Mapping[Key, tuple[Terminal, ...]]

    def __post_init__(self):
        if (
            not self.compatibility
            or not self.bank_id
            or type(self.synthetic) is not bool
            or not isinstance(self.action, Grasp)
        ):
            raise ValueError("Missing terminal provenance")
        rows = {k: tuple(v) for k, v in self.records.items()}
        if (
            not rows
            or not rows.keys() <= set(keys(self.grid))
            or any(
                not seq
                or any(
                    not isinstance(r, Terminal) or r.outcome is Outcome.DIVERT
                    for r in seq
                )
                for seq in rows.values()
            )
        ):
            raise ValueError("Invalid grasp records")
        object.__setattr__(self, "records", MappingProxyType(rows))


type Transport = Callable[[Information, Grasp], Evidence]
type Transition[Y] = Callable[[Information, Probe, Y, float], Information]
type Predictive[Y] = Callable[[Information, Probe, Callable[[Y, float], float]], float]
type Value = Callable[[Information, float], float]


def continuation[Y](
    state: Information,
    action: Probe,
    rho: float,
    predict: Predictive[Y],
    update: Transition[Y],
    value: Value,
) -> float:
    """The supplied joint kernel integrates the callback over (observation,duration)."""
    finite(rho, "rate")
    if state.remaining == 0 or not isinstance(action, Probe):
        raise ValueError("Probe unavailable")

    def branch(y: Y, h: float) -> float:
        nonnegative(h, "probe duration")
        successor = update(state, action, y, h)
        if (
            successor.remaining != state.remaining - 1
            or successor.observed != state.observed
        ):
            raise ValueError("Invalid probe successor")
        return value(successor, rho) - rho * h

    return finite(predict(state, action, branch), "continuation")


@dataclass(frozen=True)
class Payoff:
    reward: float
    duration: float

    def utility(self, rho: float) -> float:
        return self.reward - finite(rho, "rate") * self.duration


@dataclass(frozen=True)
class Pricing:
    parameters: ConstitutiveParameters
    tiers: Tiers
    cost: float
    table: ValueTable | None = None
    drop_cost: float = 0.0

    def __post_init__(self):
        nonnegative(self.drop_cost, "drop cost")
        nonnegative(self.cost, "diversion cost")
        if self.table is not None and self.table.tiers != self.tiers:
            raise ValueError("Wrong value schedule")

    def residual(self, state: Information) -> float:
        prior = state.observed.prior
        if self.table is not None and self.table.prior != prior:
            raise ValueError("Wrong population")
        a = state.prediction.exposure(self.parameters)
        p = state.belief.probabilities
        total = 0.0
        for i, k in enumerate(prior.grid.stiffness):
            for j, weight in enumerate(p[i]):
                if weight:
                    w = (
                        self.tiers.expected(prior, k, a[i, j])
                        if self.table is None
                        else self.table.rows[i](a[i, j])
                    )
                    total += float(weight) * w
        return total

    def divert(self, state: Information, duration: float) -> Payoff:
        nonnegative(duration, "diversion seconds")
        return Payoff(self.residual(state) - self.cost, duration)

    def grasp(
        self,
        state: Information,
        action: Grasp,
        transport: Transport,
        *,
        compatibility: str,
        bank_id: str,
        allow_synthetic: bool = False,
    ) -> Payoff:
        evidence = transport(state, action)
        grid = state.belief.grid
        if (
            evidence.grid != grid
            or evidence.action != action
            or evidence.compatibility != compatibility
            or evidence.bank_id != bank_id
            or (evidence.synthetic and allow_synthetic is not True)
        ):
            raise ValueError("Incompatible or synthetic terminal evidence")
        p = dict(zip(keys(grid), state.belief.probabilities.flat, strict=True))
        a = dict(
            zip(
                keys(grid), state.prediction.exposure(self.parameters).flat, strict=True
            )
        )
        return Payoff(
            *expected_terminal(
                p,
                evidence.records,
                a,
                self.tiers,
                beta=self.parameters.beta,
                eta=self.parameters.eta,
                cost=self.cost,
                drop_cost=self.drop_cost,
                prior=state.observed.prior,
                table=self.table,
            )
        )
