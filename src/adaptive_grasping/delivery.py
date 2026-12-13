"""Provisional physical predicates. Invalid traces cannot become economic records."""

from dataclasses import dataclass

import numpy as np

from adaptive_grasping.economics import Outcome
from adaptive_grasping.mechanics import nonnegative, positive


class InvalidExecution(ValueError):
    """Exclude the entire execution from both successes and failures."""


def sustained(mask):
    # 12 successive samples at the qualified 250 microsecond timestep.
    return np.flatnonzero(
        np.convolve(mask.astype(int), np.ones(12, dtype=int), "valid") == 12
    )


def classify(rows, *, clearance, abort, returned, interference=False):
    """One P trace in qualify.run column order, sampled before integration."""
    r = np.asarray(rows)
    if (
        r.shape != (11000, 27)
        or not np.isfinite(r).all()
        or interference
        or not np.isfinite(clearance)
        or clearance <= 0
        or not np.allclose(r[:, 2], np.arange(11000) * 0.00025, atol=1e-12, rtol=0)
        or np.any((r[:, 8] < 0.05) | (r[:, 8] > 0.185))
        or (abort is not None and not 0 < abort <= 1.7)
        or np.any(np.diff(r[:, 17:19], axis=0) < 0)
    ):
        raise InvalidExecution("Invalid apparatus or trace")
    t = r[:, 2]
    x, y, z = r[:, 21:24].T
    support = r[:, 13] > 1e-6
    held = r[:, 11:13].min(1) > 1e-6
    at_goal = np.hypot(x - 0.30, y) <= 0.055
    at_source = np.hypot(x, y) <= 0.055
    if not support[1000] or not at_source[1000] or np.any(abs(r[-80:, 11:13]) > 1e-6):
        raise InvalidExecution("Unseated, unreleased or unresolved endpoint")
    rise = z - z[1000]
    lift = sustained((t >= 0.25) & (t < 1.70) & ~support & (rise >= 0.005))
    first = int(lift[0]) if lift.size else None
    free = sustained((t < 1.70) & ~support & ~held)
    loss = first is not None and bool(np.any(free >= first))
    misplaced = first is not None and bool(
        sustained((np.arange(len(t)) >= first) & (t < 1.70) & support & ~at_goal).size
    )
    intended = bool(abort is None and at_goal[6800] and (support[6800] or held[6799]))
    escaped = False
    if not support[-80:].all() or np.any(z <= 0):
        # Require loss aloft before crossing the actual table footprint, then free fall.
        outside = (abs(x - 0.15) > 0.32) | (abs(y) > 0.20)
        edge = np.flatnonzero(outside)
        below = np.flatnonzero(z <= 0)
        if (
            first is not None
            and edge.size
            and below.size
            and first < edge[0] < below[0]
            and below[0] + 80 <= len(t)
        ):
            start = int(below[0])
            escaped = bool(
                not intended
                and held[: first + 1].any()
                and np.any((free >= first) & (free + 12 <= edge[0]))
                and outside[edge[0] :].all()
                and not support[start:].any()
                and (abs(r[start:, 11:13]) <= 1e-6).all()
                and (np.diff(z[start:]) < 0).all()
                and np.allclose(
                    np.diff(z[start:], n=2) / 0.00025**2, -9.81, atol=1e-4, rtol=0
                )
            )
        if not escaped:
            raise InvalidExecution("Unresolved endpoint or inconsistent escape")
    if escaped:
        outcome = Outcome.DROP
    elif first is None:
        if not at_source[-80:].all():
            raise InvalidExecution("Displacement without clear pickup or delivery")
        outcome = Outcome.FAILED
    elif loss or misplaced or not intended:
        outcome = Outcome.DROP
    elif not at_goal[-80:].all():
        raise InvalidExecution("Post-release displacement needs separate adjudication")
    elif returned and np.any(held[: first + 1]) and z.max() > 0.10:
        outcome = Outcome.SUCCESS
    else:
        raise InvalidExecution("Missing carry or ready-state evidence")
    return outcome, {
        "workspace_escape": escaped,
        "peak_z": float(z.max()),
        "rise": float(rise[1000:].max()),
        "lift_s": None if first is None else float(t[first]),
        "loss": loss,
        "misplaced": misplaced,
        "intended_release": intended,
        "release_support": float(r[6800, 13]),
        "final_com": r[-1, 21:24].tolist(),
        "final_support": float(r[-1, 13]),
        "abort": abort,
        "clearance": clearance,
        "returned": returned,
    }


@dataclass(frozen=True)
class Routes:
    """Additional serial station occupancy in seconds. Common overhead is external."""

    reset: float
    diversion: float
    failed_return: float
    drop_return: float
    cleanup: float

    def __post_init__(self):
        for name in vars(self):
            nonnegative(getattr(self, name), name)
        positive(self.diversion, "diversion")
        positive(self.cleanup, "cleanup")
        positive(self.failed_return, "failed return")
        positive(self.drop_return, "drop return")

    def seconds(self, outcome: Outcome, simulated: float, returned: bool):
        if outcome is Outcome.DIVERT:
            if simulated or returned:
                raise InvalidExecution("Diversion does not run P")
            return self.diversion + self.reset
        if simulated != (3.75 if returned else 2.75):
            raise InvalidExecution("Incomplete measured route")
        if outcome is Outcome.SUCCESS:
            if not returned:
                raise InvalidExecution("Missing robot return")
            extra = 0.0
        elif outcome is Outcome.FAILED:
            extra = self.diversion + (0 if returned else self.failed_return)
        elif outcome is Outcome.DROP:
            extra = self.cleanup + (0 if returned else self.drop_return)
        else:
            raise InvalidExecution("Unknown route")
        return simulated + extra + self.reset
