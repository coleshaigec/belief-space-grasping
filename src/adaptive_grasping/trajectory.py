"""Spatial XZ parabola and independently supplied time law in SI units."""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple


class Sample(NamedTuple):
    position: tuple[float, float]
    first: tuple[float, float]
    second: tuple[float, float]


TimeLaw = Callable[[float], tuple[float, float, float]]


@dataclass(frozen=True)
class Parabola:
    x_start: float
    z_start: float
    length: float
    height: float

    def __post_init__(self):
        if (
            not all(
                map(
                    math.isfinite,
                    (self.x_start, self.z_start, self.length, self.height),
                )
            )
            or self.height <= 0
            or self.length == 0
        ):
            raise ValueError("Invalid parabola")

    def spatial(self, u: float) -> Sample:
        if not 0 <= u <= 1:
            raise ValueError("u outside [0,1]")
        h = 4 * self.height
        return Sample(
            (self.x_start + self.length * u, self.z_start + h * u * (1 - u)),
            (self.length, h * (1 - 2 * u)),
            (0, -2 * h),
        )

    def timed(self, t: float, law: TimeLaw) -> Sample:
        u, v, a = law(t)
        if not math.isfinite(v) or not math.isfinite(a):
            raise ValueError("Invalid time derivatives")
        p, (dx, dz), (_, ddz) = self.spatial(u)
        return Sample(p, (dx * v, dz * v), (dx * a, ddz * v * v + dz * a))


@dataclass(frozen=True)
class Quintic:
    """Candidate only. Returns u, du/dt, d²u/dt²."""

    duration: float

    def __call__(self, t: float) -> tuple[float, float, float]:
        T = self.duration
        if not math.isfinite(T) or T <= 0 or not 0 <= t <= T:
            raise ValueError("Invalid duration or sample time")
        s = t / T
        r = min(s, 1 - s)
        u = r**3 * (10 - 15 * r + 6 * r * r)
        return (
            u if s <= 0.5 else 1 - u,
            30 * s * s * (1 - s) ** 2 / T,
            60 * s * (1 - s) * (1 - 2 * s) / T**2,
        )
