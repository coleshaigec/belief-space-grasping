"""Grasp-required numerical experiments. Select all policies before opening evaluation."""

import json
import math
import sys
from dataclasses import asdict
from itertools import product
from pathlib import Path
from time import perf_counter as clock

import numpy as np
from scipy.special import entr

from adaptive_grasping.controller import posteriors

if __package__:
    from experiments import production_experiment as pe
else:
    import production_experiment as pe


def select(rows):
    top = max(x["rho"] for x in rows)
    return next(x for x in rows if x["rho"] >= top - 1e-12)


def calibration(i):
    states = pe.initial_states(i)
    rows = []
    for n in range(3):
        for seq in product(i["probes"], repeat=n):
            start = clock()
            rho, psi = pe.solve_fixed_rate(i, states, seq)
            rows.append(
                {
                    "sequence": seq,
                    "rho": rho,
                    "rho_residual": psi(rho),
                    "seconds": clock() - start,
                }
            )
    winners = [select([r for r in rows if len(r["sequence"]) == n]) for n in range(3)]
    best = select(rows)
    start = clock()
    rho, psi = pe.solve_adaptive_rate(i, states)
    adaptive = {
        "sequence": None,
        "rho": rho,
        "rho_residual": psi(rho),
        "seconds": clock() - start,
    }
    assert (
        len(rows) == 21
        and rho >= best["rho"] - 1e-10
        and max(abs(x["rho_residual"]) for x in rows + [adaptive]) < 1e-10
    )
    return rows, winners + [best, adaptive]


def entropy(p):
    return entr(p).sum(axis=-1) / math.log(2)


def stats(b, grid):
    result = {"bits": entropy(b.ravel())}
    for name, p, axis in [
        ("k", b.sum(1), grid.stiffness),
        ("mu", b.sum(0), grid.friction),
    ]:
        result[name + "_bits"] = entropy(p)
        result[name + "_variance"] = p @ (np.array(axis) - p @ axis) ** 2
    return result


def public_value(i, s):
    t = i["terminal_model"]
    exposure = s.prediction.exposure(t.pricing.parameters)
    return sum(
        np.interp(a, x, y) @ p
        for a, p, (x, y) in zip(exposure, s.belief.probabilities, t.tables, strict=True)
    )


def evaluate(i, j, policy, seq):
    env = pe.Station(
        i["prior"],
        i["evaluation_bank"],
        j,
        i["model"],
        i["tiers"],
        i["cost"],
        i["overhead"],
        i["budget"],
        transport=i["transport"],
        noncontact=i["noncontact"],
        drop_cost=i.get("drop_cost", 0.0),
    )
    s = pe.Information.initial(env.observe(), env.budget)
    initial = public_value(i, s)
    history = []
    while True:
        a = (
            seq[len(history)]
            if seq and len(history) < len(seq)
            else policy.decide(s)[0]
        )
        if not isinstance(a, pe.Probe):
            break
        b = s.belief.probabilities.ravel()
        node = pe.expand_probe(i, s.observed, s.prediction, a)
        _, mass, post = posteriors(b, node.likelihood)
        y = env.probe(a)
        s = i["model"].update(s, a, y)
        history.append(
            dict(
                kind=a.kind.name,
                force=a.force,
                seconds=node.seconds,
                physical_seconds=i["model"].protocol(a).seconds,
                features=y.features,
                expected_gain=entropy(b) - mass @ entropy(post),
                **stats(s.belief.probabilities, i["grid"]),
            )
        )
    expected = public_value(i, s)
    pre = env.state
    assert isinstance(a, pe.Grasp)
    c = env.grasp(a)
    assert c.final is not None
    h = c.terminal
    tiers = i["tiers"]

    def grade(d):
        return ("I", "II", "III", "IV")[
            sum(d >= t for t in (tiers.d1, tiers.d2, tiers.d3))
        ]

    return {
        "scenario": asdict(env.item.scenario),
        "audit_truth": [env.item.stiffness, env.item.friction],
        "scenario_id": env.item.scenario.scenario_id,
        "history": history
        + [{"kind": "GRASP", "force": a.force, "seconds": h.terminal_duration}],
        "actions": [v["kind"] for v in history] + [a.force],
        "probe_count": len(history),
        "terminal_increments": [
            h.incremental_normal_exposure,
            h.incremental_abrasion_exposure,
        ],
        "gross": c.gross,
        "outcome": h.outcome.name,
        "reward": c.reward,
        "duration": c.duration,
        "incoming_damage": env.item.initial.damage,
        "probe_damage": pre.damage,
        "final_damage": c.final.damage,
        "normal_exposure": c.final.normal_exposure,
        "abrasion_exposure": c.final.abrasion_exposure,
        "incoming_grade": grade(env.item.initial.damage),
        "probe_grade": grade(pre.damage),
        "grade": grade(c.final.damage),
        "incoming_value": tiers.value(env.item.initial.damage),
        "probe_value": tiers.value(pre.damage),
        "expected_incoming": initial,
        "expected_postprobe": expected,
    }


def encode(row):
    return {
        **row,
        "sequence": None
        if row["sequence"] is None
        else [{"kind": a.kind.name, "force": a.force} for a in row["sequence"]],
    }


def run(cfg, dest):
    start = clock()
    i = pe.build_inputs(cfg, Path(cfg["transport_artifact"]))
    assert cfg["grasp_required"] and len(i["terminal_model"].actions) == 6
    inventory, winners = calibration(i)
    results = []
    definitions = []
    for n, row in enumerate(winners):
        t = clock()
        seq = row["sequence"]
        policy = (pe.adaptive_policy if seq is None else pe.terminal_only_policy)(
            i, row["rho"]
        )
        records = (
            results[len(seq)]["per_workpiece"]
            if n == 3 and seq is not None
            else [
                evaluate(i, j, policy, seq) for j in range(i["evaluation_bank"].count)
            ]
        )
        rate = math.fsum(r["reward"] for r in records) / math.fsum(
            r["duration"] for r in records
        )
        definitions.append(
            {
                "name": f"P{n}",
                "family": "adaptive" if n == 4 else "fixed",
                "fixed_probe_sequence": encode(row)["sequence"],
            }
        )
        results.append(
            dict(
                name=f"P{n}",
                **encode(row),
                per_workpiece=records,
                reward_rate=rate,
                probe_count_total=sum(r["probe_count"] for r in records),
                runtime_seconds=clock() - t,
            )
        )
    elapsed = clock() - start
    data = {
        "config": {**cfg, "policies": definitions},
        "inventory": list(map(encode, inventory)),
        "policies": results,
        "elapsed_seconds": elapsed,
        "prior": stats(np.array(cfg["prior"]["joint"]), i["grid"]),
    }
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "production-experiment.json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False)
    )
    print(
        dest,
        round(elapsed, 2),
        [round(r["reward_rate"], 6) for r in results],
        results[3]["sequence"],
        results[4]["probe_count_total"],
        flush=True,
    )


if __name__ == "__main__":
    run(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
