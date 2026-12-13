"""Experimental free-node central bonds. SI units, no simulator dependency."""

import math
from dataclasses import dataclass

import numpy as np

from adaptive_grasping.mechanics import nonnegative, positive


@dataclass(frozen=True)
class Bonds:
    k: float
    gamma: float
    tau: float
    damping: float

    def __post_init__(self):
        positive(self.k, "edge stiffness")
        positive(self.tau, "relaxation time")
        nonnegative(self.gamma, "compliance")
        nonnegative(self.damping, "edge viscosity")

    def advance(self, s, b, dt):
        nonnegative(dt, "dt")
        if self.gamma == 0:
            return b * 0.0
        g = 1 + self.gamma
        return b + (self.gamma * s / g - b) * (-math.expm1(-g * dt / self.tau))

    def force(self, s, b, rate):
        return self.k * (s - b if self.gamma else s) + self.damping * rate

    def energy(self, s, b):
        return (
            self.k * 0.5 * ((s - b) ** 2 + b * b / self.gamma if self.gamma else s * s)
        )


def pole_shortening(points, poles, diameter):
    """Positive shortening of initially opposite material landmarks."""
    a, b = poles
    return max(0.0, diameter - float(np.linalg.norm(points[b] - points[a])))


class Network:
    def __init__(self, rest, edges, target, gamma, tau, damping):
        self.rest = rest.copy()
        self.a, self.b = edges.T.copy()
        edge = rest[self.b] - rest[self.a]
        self.length = np.linalg.norm(edge, axis=1)
        e = edge / self.length[:, None]
        matrix = np.zeros((len(edge), len(rest), 3))
        matrix[np.arange(len(edge)), self.a] = -e
        matrix[np.arange(len(edge)), self.b] = e
        B = matrix.reshape(len(edge), -1)
        self.poles = rest[:, 1].argmin(), rest[:, 1].argmax()
        load = np.zeros_like(rest)
        load[self.poles[0], 1] = 1.0
        load[self.poles[1], 1] = -1.0
        # ||(B.T)^+ load||² = load.T (B.T B)^+ load. Avoid squaring
        # the condition number. Discard roundoff at dimension-scaled float64 eps.
        cutoff = max(B.shape) * np.finfo(B.dtype).eps
        tension, _, rank, _ = np.linalg.lstsq(B.T, load.ravel(), rcond=cutoff)
        if rank != B.shape[1] - 6:
            raise ValueError(f"Expected six rigid modes, got {B.shape[1] - rank}")
        k = target * (tension @ tension)
        self.law = Bonds(float(k), gamma, tau, damping)
        self.memory = np.zeros(len(edge))

    def apply(self, pos, vel, dt):
        edge = pos[self.b] - pos[self.a]
        lengths = np.linalg.norm(edge, axis=1)
        axis = edge / lengths[:, None]
        stretch = lengths - self.length
        rate = ((vel[self.b] - vel[self.a]) * axis).sum(1)
        force = self.law.force(stretch, self.memory, rate)[:, None] * axis
        nodal = np.zeros_like(pos)
        np.add.at(nodal, self.a, force)
        np.add.at(nodal, self.b, -force)
        self.memory = self.law.advance(stretch, self.memory, dt)
        return nodal, stretch
