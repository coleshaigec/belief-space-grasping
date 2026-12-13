"""Synthetic classification and bank checks. No physical simulations or batch launches."""

import json
from dataclasses import replace
from runpy import run_path

import numpy as np
import pytest

from adaptive_grasping.delivery import InvalidExecution, Routes, classify
from adaptive_grasping.economics import Outcome

tools = run_path("scc/transport17.py")


def trace():
    r = np.zeros((11000, 27))
    t = r[:, 2] = np.arange(len(r)) * 0.00025
    r[:, 8] = 0.05
    r[:, 23] = 0.02
    r[:, 13] = 0.6
    r[(t >= 0.4) & (t < 1.7), 11:13] = 0.9
    return r


def transport():
    r = trace()
    u = np.clip((r[:, 2] - 0.7) / 0.9, 0, 1)
    r[:, 21] = 0.3 * u
    r[:, 23] += 0.4 * u * (1 - u)
    r[(u > 0) & (u < 1), 13] = 0
    return r


def test_delivery():
    r = transport()
    r[:, 15] = 0.005
    kw = {"clearance": 0.008, "abort": None, "returned": True}
    assert classify(r, **kw)[0] is Outcome.SUCCESS
    r[6400:6810, 13] = 0  # intended release before touching down
    assert classify(r, **kw)[0] is Outcome.SUCCESS
    rolled = r.copy()
    rolled[8000:, 21] = 0.2
    with pytest.raises(InvalidExecution):
        classify(rolled, **kw)
    r[4200:4300, 11:13] = 0
    assert classify(r, **kw)[0] is Outcome.DROP
    r[4200:, 21] = 0.12
    assert classify(r, clearance=0.008, abort=1.05, returned=False)[0] is Outcome.DROP
    r = trace()
    r[3100:3116, 13] = 0
    r[3100:3116, 23] += 0.001
    assert classify(r, clearance=0.008, abort=0.8, returned=False)[0] is Outcome.FAILED
    for bad in [{"clearance": 0}, {"interference": True}, {"returned": False}]:
        with pytest.raises(InvalidExecution):
            classify(transport(), **(kw | bad))
    r[800, 21] = np.nan
    with pytest.raises(InvalidExecution):
        classify(r, **kw)
    with pytest.raises(InvalidExecution):
        classify(transport()[:-1], **kw)


def test_approved_route_times_wb18b():
    routes = Routes(
        reset=0.25,
        diversion=0.50,
        failed_return=1.00,
        drop_return=1.00,
        cleanup=2.00,
    )
    assert routes.seconds(Outcome.SUCCESS, 3.75, True) == pytest.approx(4.00)
    assert routes.seconds(Outcome.FAILED, 2.75, False) == pytest.approx(4.50)
    assert routes.seconds(Outcome.DROP, 2.75, False) == pytest.approx(6.00)
    assert routes.seconds(Outcome.DIVERT, 0.0, False) == pytest.approx(0.75)


def test_serial_times():
    t = Routes(reset=0.25, diversion=0.5, failed_return=0.75, drop_return=1, cleanup=2)
    for outcome, physical, returned, total in [
        (Outcome.SUCCESS, 3.75, True, 4),
        (Outcome.FAILED, 2.75, False, 4.25),
        (Outcome.DROP, 2.75, False, 6),
        (Outcome.DROP, 3.75, True, 6),
        (Outcome.DIVERT, 0, False, 0.75),
    ]:
        assert t.seconds(outcome, physical, returned) == total
    with pytest.raises(ValueError):
        replace(t, cleanup=-1)
    with pytest.raises(InvalidExecution):
        t.seconds(Outcome.SUCCESS, 2.75, False)


def test_design():
    plans = tools["candidate"]
    principal = plans("principal")
    trials = principal["trials"]
    assert len({t["id"] for t in trials}) == len(trials) == 3000
    assert plans("principal", 21)["trials"][:3000] == trials
    sets = {}
    for trial in trials:
        p = trial["params"]
        sets.setdefault(tuple(p["cell"]), set()).add(p["scenario"]["scenario_id"])
    assert len(sets) == 150 and all(
        x == next(iter(sets.values())) and len(x) == 20 for x in sets.values()
    )
    pilot = plans("pilot")
    assert len(pilot["trials"]) == 16
    assert not next(iter(sets.values())).intersection(
        t["params"]["scenario"]["scenario_id"] for t in pilot["trials"]
    )
    assert (
        sum(p["limits"]["tasks"] * p["limits"]["seconds"] for p in (principal, pilot))
        == 136200
    )


def test_stage_merge(tmp_path):
    mode = "pilot"
    sha = "a" * 64
    plan = tools["candidate"](mode)
    tools["write"](tmp_path / "candidate.json", plan)
    tools["bind"](tmp_path, mode, sha)
    raw = (tmp_path / "input/bank.json").read_bytes()
    out = tmp_path / "output"

    def fake(p):
        sc = p["scenario"]
        return {
            "id": sc["scenario_id"],
            "cell": p["cell"],
            "scenario": sc,
            "history": list(p["history"]),
            "outcome": "FAILED",
            "x": 0,
            "normal": 0,
            "work": 0,
            "simulated": 2.75,
            "diagnostics": {
                "lift_s": None,
                "returned": False,
                "force_target": p["cell"][2],
                "clearance": 0.008,
                "final_support": 0.6,
            },
        }

    def process(task):
        tools["driver"]["process"](raw, tools["digest"](raw), out, 4, task, fake)

    for i in (3, 1, 3, 4):
        process(i)
    merge = tools["merge"]
    with pytest.raises(ValueError):
        merge(tmp_path, mode, sha, None)
    process(2)
    merge(tmp_path, mode, sha, None)
    with pytest.raises(ValueError):
        merge(tmp_path, mode, "b" * 64, None)
    p = out / "part-1-0.json"
    obj = json.loads(p.read_bytes())
    obj["data"]["result"]["work"] = -1
    p.write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        merge(tmp_path, mode, sha, None)


def test_synthetic_tensor():
    from dataclasses import asdict

    from adaptive_grasping.scenarios import BankSpec, identity
    from adaptive_grasping.transport import Transport

    # One synthetic ID repeated across cells only. No physical evidence exported.
    pop = tools["pop"]
    plan = tools["candidate"]("principal")
    spec = BankSpec(pop, "characterization", 1901, 1, True)
    sc = asdict(spec.sample(0))
    bank = {"metadata": spec.metadata, "scenarios": [sc]}
    plan.update(
        image="test",
        synthetic=True,
        workpieces=bank,
        bank_id=identity(bank),
        trials=plan["trials"][:150],
    )
    rows = []
    for trial in plan["trials"]:
        p = trial["params"]
        p["scenario"] = sc
        trial["id"] = identity([plan["implementation"], p])
        rows.append(
            {
                "id": sc["scenario_id"],
                "scenario": sc,
                "cell": p["cell"],
                "history": [],
                "outcome": "FAILED",
                "x": 0.0,
                "normal": 0.01,
                "work": 0.001,
                "simulated": 2.75,
                "diagnostics": {
                    "lift_s": None,
                    "returned": False,
                    "force_target": p["cell"][2],
                    "clearance": 0.008,
                    "final_support": 0.6,
                },
            }
        )
    routes = Routes(0.25, 0.5, 0.75, 1.0, 2.0)
    obj = tools["artifact"](plan, rows, routes)
    assert obj["synthetic"] and obj["source"] == "synthetic"
    assert obj["records"][0]["duration"] == 4.25
    assert len(obj["counts"]) == 150 and all(
        c["N"] == c["B"] == 1 for c in obj["counts"]
    )
    with pytest.raises(ValueError):
        Transport(
            obj, tools["grid"], pop, source="production", expected_digest=identity(obj)
        )
    with pytest.raises(ValueError):
        tools["artifact"](plan, rows[:-1], routes)
    with pytest.raises(ValueError):
        tools["artifact"](plan, rows[:-1] + [rows[0]], routes)


def test_escape_evidence():
    r = transport()
    t = r[:, 2]
    r[t >= 1.15, 11:14] = 0
    r[:, 22] = np.maximum(t - 1.15, 0) * 0.9
    fall = t >= 1.6
    r[fall, 23] = 0.02 - 4.905 * (t[fall] - 1.6) ** 2
    kw = {"clearance": 0.008, "abort": 1.15, "returned": False}
    outcome, d = classify(r, **kw)
    assert outcome is Outcome.DROP and d["workspace_escape"]
    for col, value in [(23, -7.0), (23, np.nan), (22, 0.0)]:
        bad = r.copy()
        bad[-1, col] = value
        with pytest.raises(InvalidExecution):
            classify(bad, **kw)
    r[:, 11:13] = 0
    with pytest.raises(InvalidExecution):
        classify(r, **kw)


def test_isolation(tmp_path):
    driver = tools["driver"]
    raw = tools["encode"](
        {
            "kind": "characterization",
            "image": "local",
            "trials": [{"id": str(i), "params": i} for i in range(3)],
        }
    )
    args = (raw, tools["digest"](raw), tmp_path, 1)
    seen = []

    def run(i):
        seen.append(i)
        if i == 1:
            raise ArithmeticError("QACC")
        return {"value": i}

    for _ in range(2):
        assert [x["result"]["value"] for x in driver["process"](*args, 1, run)] == [
            0,
            2,
        ]
    assert seen == [0, 1, 2]
    failure = json.loads((tmp_path / "invalid-1-1.json").read_text())["data"]
    assert failure["key"]["id"] == "1" and failure["message"] == "QACC"
    with pytest.raises(ValueError, match="Invalid trials"):
        driver["process"](*args, 0, run)


def test_split():
    a, b, full = [tools["candidate"](m) for m in ("first10", "next10", "principal")]
    assert len(a["trials"]) == len(b["trials"]) == 1500
    assert a["trials"] + b["trials"] == full["trials"]
    assert a["bank_id"] == b["bank_id"] == full["bank_id"]


def test_admission_warning(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.syspath_prepend("experiments/volumetric")
    q = run_path("experiments/volumetric/qualify.py")
    for command in (0.5, 0.75, 1, 1.25, 1.5, 2):
        threshold = 0.85 * command
        assert q["engaged"](threshold, command, command)
        assert not q["engaged"](command, np.nextafter(threshold, 0), command)
    assert not q["engaged"](0.6, 0.6, 1)
    with pytest.raises(ArithmeticError, match="warnings"):
        q["check_step"](
            SimpleNamespace(warning=SimpleNamespace(number=np.ones(2))),
            object(),
            SimpleNamespace(law=SimpleNamespace(k=500)),
            np.zeros(3),
            0.0018,
        )
