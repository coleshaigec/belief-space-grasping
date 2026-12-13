"""Headless transport execution on a supplied, immutable scenario."""

import json
from pathlib import Path

import numpy as np
from cradle16 import CFG, Audit
from qualify import run


def physical(root, name, scenario, cell, history):
    k, mu, g = cell
    opt = Audit(root / name, scenario.geometry.a / 0.03, True)
    opt.options["scenario"] = scenario
    run(
        root,
        name,
        history + "P",
        k=k,
        mu=mu,
        probe=0.35,
        traction=0.20,
        terminal_force=g,
        dt=CFG["dt"],
        diagnostic=opt,
        probe_opening=0.054,
    )
    path = root / name
    summary = json.loads(path.with_suffix(".json").read_text())
    with (
        np.load(path.with_suffix(".npz")) as log,
        np.load(path.with_suffix(".audit.npz")) as audit,
    ):
        return summary, log["rows"], audit["snap"], audit["ready"]


def record(summary, rows, snap, ready):
    from report16 import replay_step

    from adaptive_grasping.delivery import InvalidExecution, classify
    from adaptive_grasping.mechanics import (
        ConstitutiveParameters,
        KelvinSLS,
        WorkpieceState,
    )

    actions = summary["actions"]
    dt = summary["dt"]
    step = summary["steps"][-1]
    if (
        actions not in ("P", "TP", "NP", "NTP")
        or step["action"] != "P"
        or dt != 0.00025
        or summary["initial_contacts"]
        or not np.isfinite(snap).all()
        or not np.isfinite(rows).all()
        or step["duration"] != 2.75
    ):
        raise InvalidExecution("Invalid protocol or initialization")
    prior = rows[rows[:, 1] < len(actions) - 1]
    terminal = rows[rows[:, 1] == len(actions) - 1]
    returned = summary.get("return_seconds", 0) == 1.0
    if returned and (
        len(ready) != 4
        or not np.allclose(ready, [0, 0.05, 0.03, 0.03], rtol=0, atol=0.0001)
    ):
        raise InvalidExecution("Ready target missed")
    if not np.allclose(terminal[1000, 5:7], 0.03, rtol=0, atol=1e-5):
        raise InvalidExecution("Preclosure not established")
    outcome, d = classify(
        terminal,
        clearance=summary["minimum_clearance"],
        abort=step["abort"],
        returned=returned,
    )
    sc = summary["scenario"]
    state = WorkpieceState()
    sls = KelvinSLS(
        summary["k"],
        2 * sc["geometry"]["b"],
        ConstitutiveParameters(1, 0.2, 0, 2.7, 0.1),
    )
    for left, right in prior[:, 11:13]:
        state, _ = replay_step(sls, state, left, right, dt)
    command = float(terminal[:, 20].max())
    bilateral = terminal[:, 11:13].min(1)
    hits = np.flatnonzero((terminal[:, 2] <= 0.64) & (bilateral >= 0.85 * command))
    d.update(
        edge_k=summary["edge_k"],
        admission_s=float(terminal[hits[0], 2]) if hits.size else None,
        peak_bilateral=float(bilateral[terminal[:, 2] <= 0.64].max()),
        precommit_com=snap[-3, :3].tolist(),
        bond_norm=step["start_memory"],
        previous_exposures=terminal[0, 17:19].tolist(),
        ready=ready.tolist(),
        probe_seconds=len(prior) * dt,
        force_target=float(terminal[:, 20].max()),
    )
    if "T" in actions:
        r = rows[rows[:, 1] == actions.index("T")]
        w = r[(r[:, 2] >= 0.65) & (r[:, 2] < 0.95)]
        d.update(
            traction_support=float(w[:, 13].min()),
            bilateral=float(np.mean(w[:, 11:13].min(1) > 1e-6)),
            slip=float(w[:, 15].sum() * dt),
            stroke_work=float(w[:, 19].sum() * dt),
        )
    rec = {
        "id": sc["scenario_id"],
        "cell": [summary["k"], summary["jaw"], d["force_target"]],
        "scenario": sc,
        "history": list(actions[:-1]),
        "x": state.x,
        "outcome": outcome.name,
        "normal": step["normal"],
        "work": step["work"],
        "simulated": step["duration"] + summary.get("return_seconds", 0),
        "diagnostics": d,
    }
    json.dumps(rec, allow_nan=False)
    return rec


def evaluate(params):
    import tempfile

    from adaptive_grasping.scenarios import Geometry, Scenario

    cfg = json.loads(Path("configs/transport17.json").read_text())
    s = params["scenario"]
    scenario = Scenario(
        s["scenario_id"],
        Geometry(**s["geometry"]),
        tuple(s["position"]),
        tuple(s["orientation_wxyz"]),
    )
    k, mu, g = params["cell"]
    grid = cfg["grid"]
    if (
        k not in grid["stiffness"]
        or mu not in grid["friction"]
        or g not in grid["force"]
        or params["history"] not in ("", "T")
    ):
        raise ValueError("Unapproved physical inputs")
    with tempfile.TemporaryDirectory() as tmp:
        result = record(
            *physical(Path(tmp), "trial", scenario, (k, mu, g), params["history"])
        )
        if result["cell"] != params["cell"]:
            raise ValueError("Commanded cell mismatch")
        return result


if __name__ == "__main__":
    for path in [
        *(Path("outputs/wb17b/local").glob("*.json")),
        *(Path("outputs/wb17a/run") / f"{name}.json" for name in ("low", "large")),
    ]:
        audit = np.load(path.with_suffix(".audit.npz"))
        print(
            json.dumps(
                [
                    path.stem,
                    record(
                        json.loads(path.read_text()),
                        np.load(path.with_suffix(".npz"))["rows"],
                        audit["snap"],
                        audit["ready"],
                    ),
                ]
            )
        )
