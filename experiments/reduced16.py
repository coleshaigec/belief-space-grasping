"""Synthetic local verification only. Explicitly prohibit simulator imports when run."""

import sys


class Block:
    def find_spec(self, fullname, *args):
        if fullname.split(".")[0] == "mujoco":
            raise AssertionError(fullname)


if __name__ == "__main__":
    sys.meta_path.insert(0, Block())

import json
import statistics
import timeit
from pathlib import Path

from adaptive_grasping.characterization import Grid
from adaptive_grasping.decision import Grasp
from adaptive_grasping.economics import Outcome, Terminal, realize
from adaptive_grasping.incoming import DamageMarginal, Prior, Tiers
from adaptive_grasping.information import Information, Probe, ProbeKind
from adaptive_grasping.mechanics import ConstitutiveParameters
from adaptive_grasping.reduced import Gaussian, Model, Protocol, Station
from adaptive_grasping.scenarios import BankSpec, Population

F = json.loads(Path("configs/reduced-synthetic.json").read_text())
INC = json.loads(Path("configs/incoming-synthetic.json").read_text())
BANK = BankSpec(
    Population.parse(
        json.loads(Path("configs/scenario-smoke.json").read_text())["population"]
    ),
    F["namespace"],
    F["seed"],
    F["count"],
    F["synthetic"],
)
PRIOR = Prior(Grid(**F["grid"]), F["joint"], DamageMarginal(**INC["damage"]), F["r"])
W = Tiers(**INC["tiers"])
C = ConstitutiveParameters(**F["mechanics"])


def protocol(spec):
    return Protocol(
        spec["hold"],
        spec["recovery"],
        spec["relative_slide"],
        Gaussian(spec["covariance"]),
    )


MODEL = Model(C, protocol(F["normal"]), protocol(F["traction"]))
N, T = (
    Probe(ProbeKind.NORMAL, F["actions"][0]),
    Probe(ProbeKind.TRACTION, F["actions"][1]),
)
G = Grasp(PRIOR.grid.force[0])
ROWS = tuple(Terminal(Outcome[key], ln, ls, h) for key, ln, ls, h in F["rows"])


def station(i):
    return Station(PRIOR, BANK, i, MODEL, W, F["cost"], F["overhead"], 2)


def kernel(k, mu, action, x, geometry, rng):
    return ROWS[rng.integers(len(ROWS))]


def cycle(i):
    env = station(i)
    s = Information.initial(env.observe(), 2)
    readings = []
    for action in (N, T):
        reading = env.probe(action)
        readings.append(reading)
        s = MODEL.update(s, action, reading)
    result = env.grasp(G, kernel)
    return (
        env.item.scenario.scenario_id,
        readings,
        s.belief.probabilities.tolist(),
        result,
    )


def benchmark():
    env = station(0)
    k, mu = env.item.stiffness, env.item.friction
    geometry = env.observe().geometry
    base = Information.initial(env.observe(), 2)
    first = env.probe(N)
    s = MODEL.update(base, N, first)
    before = env.state
    second = env.probe(T)
    _, mean = MODEL.actual(before, k, mu, 2 * geometry.b, T)

    def plant():
        middle, _ = MODEL.actual(env.item.initial, k, mu, 2 * geometry.b, N)
        return MODEL.actual(middle, k, mu, 2 * geometry.b, T)

    def generation():
        MODEL.normal.noise.sample((0.001,), env.rng(0, 0))
        MODEL.traction.noise.sample(mean, env.rng(0, 1))

    def inference():
        return MODEL.update(MODEL.update(base, N, first), T, second)

    def sample():
        return kernel(k, mu, G, env.state.x, geometry, env.rng(1, 0))

    assert s.remaining == 1
    for name, fn in [
        ("plant", plant),
        ("observations", generation),
        ("updates", inference),
        ("kernel", sample),
        (
            "accounting",
            lambda: realize(ROWS[0], env.state, C, W, 0.15, 0.5, tuple(env.durations)),
        ),
        ("cycle", lambda: cycle(0)),
    ]:
        fn()
        values = [
            round(1e6 * x / 40, 3) for x in timeit.repeat(fn, number=40, repeat=9)
        ]
        print(name, "microseconds", statistics.median(values), values)


if __name__ == "__main__":
    print(cycle(0))
    assert cycle(0) == cycle(0) and "mujoco" not in sys.modules
    print("R5 passed")
    if "--benchmark" in sys.argv:
        benchmark()
