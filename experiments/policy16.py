"""Synthetic engineering verification only. No physical characterization."""

import sys


class Block:
    def find_spec(self, fullname, *args):
        if fullname.split(".")[0] == "mujoco":
            raise AssertionError(fullname)


if __name__ == "__main__":
    sys.meta_path.insert(0, Block())

import json
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path
from runpy import run_path
from statistics import median
from time import perf_counter

import numpy as np

from adaptive_grasping.characterization import Grid
from adaptive_grasping.controller import (
    Controller,
    TerminalModel,
    cells,
    execute,
    terminal_rate,
)
from adaptive_grasping.decision import Pricing
from adaptive_grasping.incoming import Prior, ValueTable
from adaptive_grasping.information import Belief, Information, Probe
from adaptive_grasping.reduced import Station
from adaptive_grasping.scenarios import BankSpec, Population, identity
from adaptive_grasping.transport import Transport

base = run_path("experiments/reduced16.py")
N, T, model, W, C = [base[k] for k in ("N", "T", "MODEL", "W", "C")]
bank = BankSpec(
    Population.parse(
        json.loads(Path("configs/nominal.json").read_text())["population"]
    ),
    "evaluation",
    505,
    32,
    True,
)


def artifact(grid, g):
    domain = {
        "geometry": asdict(g),
        "grid": asdict(grid),
        "opening": 0.06,
        "min_z": 0.05,
        "implementation": "wb16b-synthetic",
        "apparatus": "mock",
        "cradle": {"height": 0.0062},
        "mesh": "mock",
        "protocol": "mock",
        "outcome_definition": "synthetic",
        "work_definition": "synthetic",
        "dt": 0.00025,
    }
    rows = []
    for k in grid.stiffness:
        for mu in grid.friction:
            for idx, f in enumerate(grid.force):
                match = (mu >= 0.45) == bool(idx)
                for j in range(2):
                    rows.append(
                        {
                            "cell": [k, mu, f],
                            "id": str(j),
                            "x": 0,
                            "history": [],
                            "diagnostics": {"mock": True},
                            "outcome": "SUCCESS" if match else ("FAILED", "DROP")[j],
                            "normal": (0.035, 0.065)[j] if match else 0.5,
                            "work": (0.0002, 0.0005)[j],
                            "duration": 3.75 + 0.1 * j,
                        }
                    )
    return {
        "domain": domain,
        "source": "synthetic",
        "schema": "joint-v1",
        "complete": True,
        "synthetic": True,
        "namespace": "characterization",
        "bank_id": "synthetic16b",
        "seed": 505,
        "trial_ids": ["0", "1"],
        "records": rows,
    }


def station(prior, i, tr=None):
    return Station(prior, bank, i, model, W, 0.65, 0.5, 2, transport=tr)


def fixture(n=2):
    p = base["PRIOR"]
    grid = Grid(
        tuple(np.linspace(500, 1000, n)), tuple(np.linspace(0.3, 0.6, n)), (1.0, 1.5)
    )
    prior = Prior(
        grid,
        p.joint if n == 2 else ((1 / n**2,) * n,) * n,
        p.damage,
        p.r if n == 2 else 0.0,
    )
    s = Information.initial(station(prior, 0).observe(), 2)
    data = artifact(grid, s.observed.geometry)
    tr = Transport(
        data,
        grid,
        s.observed.geometry,
        source="synthetic",
        expected_digest=identity(data),
    )
    terminal = TerminalModel(prior, Pricing(C, W, 0.65), tr, 0.7, 256)
    rho = terminal_rate(
        [(1.0, s.belief.probabilities.ravel(), terminal(s.prediction))], 0.5
    )
    return Controller(
        model, terminal, (N, T), {N: ((0.0024,),), T: ((0.001,), (0.27,))}, 2, rho
    ), s


def direct(policy, s, pricing):
    # Independent depth-one loop. Recompute mechanics and price joint rows per cell.
    def leaf(state):
        q = [pricing.residual(state) - pricing.cost - 0.7 * policy.rho]
        for e in policy.terminal.transport.actions:
            q.append(
                pricing.grasp(
                    state,
                    e.action,
                    lambda *_, e=e: e,
                    compatibility=e.compatibility,
                    bank_id=e.bank_id,
                    allow_synthetic=True,
                ).utility(policy.rho)
            )
        return q

    q = leaf(s)
    for a in policy.probes:
        means, _ = model.predict(s, a)
        protocol = model.protocol(a)
        value = -policy.rho * protocol.seconds
        for row in cells(means, protocol.noise, policy.partitions[a]):
            joint = s.belief.probabilities * row.reshape(s.belief.probabilities.shape)
            if joint.sum():
                _, nxt = model.predict(s, a)
                child = replace(
                    s,
                    prediction=nxt,
                    remaining=s.remaining - 1,
                    belief=Belief.from_probabilities(
                        s.belief.grid, joint / joint.sum()
                    ),
                )
                value += joint.sum() * max(leaf(child))
        q.append(value)
    return np.array(q)


def timing(fn):
    times = []
    for _ in range(9):
        start = perf_counter()
        fn()
        times.append((perf_counter() - start) * 1000)
    return median(times)


def run(out):
    p, s = fixture()
    print("rho", p.rho)
    for depth in range(3):
        pol = replace(p, depth=depth)
        rows = []
        for i in range(bank.count):
            start = perf_counter()
            env = station(p.terminal.prior, i, p.terminal.transport)
            cycle, actions, state = execute(env, pol)
            assert cycle.final is not None
            ms = 1000 * (perf_counter() - start)
            rows.append(
                {
                    "id": env.item.scenario.scenario_id,
                    "depth": depth,
                    "ms": ms,
                    "actions": [
                        a.kind.name if isinstance(a, Probe) else str(a) for a in actions
                    ],
                    "outcome": cycle.terminal.outcome.name,
                    "reward": cycle.reward,
                    "time": cycle.duration,
                    "damage": cycle.final.damage,
                    "value": cycle.residual,
                }
            )
        if out:
            (out / f"depth{depth}.json").write_text(json.dumps(rows, indent=2))
        print(
            depth,
            pol.decide(s),
            Counter(a for r in rows for a in r["actions"]),
            Counter(r["outcome"] for r in rows),
        )
        print(
            "mean R,T,ms",
            np.mean([[r[k] for k in ("reward", "time", "ms")] for r in rows], 0),
            "rate",
            sum(r["reward"] for r in rows) / sum(r["time"] for r in rows),
            "D,W quartiles",
            np.percentile(
                [[r["damage"], r["value"]] for r in rows], [0, 25, 50, 75, 100], axis=0
            ),
        )
    if not out:
        return
    (out / "mock.json").write_text(
        json.dumps(artifact(p.terminal.prior.grid, s.observed.geometry), indent=2)
    )
    for pol, state in [(p, s), fixture(5)]:
        pricing = replace(
            pol.terminal.pricing, table=ValueTable(pol.terminal.prior, W, 256)
        )
        ref = direct(pol, state, pricing)
        fast = replace(pol, depth=1).decide(state)[1]
        print(
            "direct ms",
            timing(
                lambda pol=pol, state=state, pricing=pricing: direct(
                    pol, state, pricing
                )
            ),
            ref,
            "max error",
            max(abs(ref - fast)),
        )
        np.testing.assert_allclose(ref, fast, atol=1e-12, rtol=0)
        extra = replace(N, force=0.75)
        expanded = replace(
            pol,
            probes=(N, T, extra),
            partitions={**pol.partitions, extra: pol.partitions[N]},
        )
        for d in range(3):
            large = replace(expanded, depth=d)
            print(
                "three probes",
                len(pol.terminal.tables),
                d,
                timing(lambda large=large, state=state: large.decide(state)),
            )
        for cuts in (
            pol.partitions,
            {
                N: ((0.0016, 0.0024, 0.0032),),
                T: ((0.00065, 0.001, 0.0013), (0.2, 0.27, 0.43)),
            },
        ):
            for d in range(3):
                ctrl = replace(pol, depth=d, partitions=cuts)
                print(
                    len(pol.terminal.tables),
                    len(cuts[N][0]) + 1,
                    d,
                    timing(lambda ctrl=ctrl, state=state: ctrl.decide(state)),
                    ctrl.decide(state),
                )


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
