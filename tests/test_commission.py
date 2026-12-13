"""WB1.9b independent fixed-sequence checks, all payoffs here synthetic."""

import json
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from adaptive_grasping.controller import Vectors
from adaptive_grasping.reduced import Gaussian

runner = run_path("experiments/production_experiment.py")
tol = 1e-12


def fixture(duration):
    # Gaussian tails round to zero at +/-50 sigma. A mean reading at
    # zero preserves the prior. Terminal actions are A, B and safe.
    protocol = NS(noise=Gaussian(((1.0,),)), seconds=duration)

    def predict(obs, pred, probe):
        return np.array([[[-50.0], [50.0]]]), pred + 1

    def leaf(pred):
        return Vectors(
            np.array([[1.0, -0.2], [-0.2, 0.6], [0.4, 0.4]]), np.full((3, 2), 2.0)
        )

    inputs = {
        "model": NS(protocol=lambda a: protocol, predict_from=predict),
        "terminal_model": leaf,
        "depth": 1,
        "overhead": 0.5,
        "probes": ("N",),
        "partitions": {"N": ((0.0,),)},
    }
    state = NS(
        belief=NS(probabilities=np.array([[0.5, 0.5]])),
        prediction=0,
        observed=None,
        remaining=2,
    )
    return inputs, state


@pytest.mark.parametrize("duration,expected", [(0.5, 0.8 / 3), (3.0, 0.8 / 5.5)])
def test_ab(duration, expected):
    inputs, s = fixture(duration)
    rho, psi = runner["solve_fixed_rate"](inputs, [s], ("N",))
    adaptive, _ = runner["solve_adaptive_rate"](inputs, [s])
    print("AB", duration, rho, psi(rho), adaptive)
    assert abs(rho - expected) < tol and abs(psi(rho)) < tol
    assert abs(adaptive - max(expected, 0.4 / 2.5)) < tol


def test_c():
    inputs, s = fixture(0.5)
    mean = max(inputs["terminal_model"](1).reward @ np.array([0.5, 0.5]))
    value = runner["apply_fixed_sequence"](inputs, s, ("N",))(0.0)
    print("C", mean, value)
    assert abs(mean - 0.4) < tol and abs(value - 0.8) < tol


def test_d():
    inputs, s = fixture(0.5)
    other = NS(**vars(s))
    other.prediction = 10

    def leaf(pred):
        return Vectors(
            np.full((1, 2), 0.6 if pred >= 10 else 1.0),
            np.full((1, 2), 4.0 if pred >= 10 else 2.0),
        )

    inputs["terminal_model"] = leaf
    for family, args, total in (
        ("terminal", (), 7),
        ("adaptive", (), 7),
        ("fixed", (("N",),), 8),
    ):
        rho, psi = runner[f"solve_{family}_rate"](inputs, [s, other], *args)
        print("D", family, rho, psi(rho))
        assert abs(rho - 1.6 / total) < tol and abs(psi(rho)) < tol


def test_e():
    # Each probe reveals a different bit. Only the final leaf pays.
    inputs, s = fixture(0.5)
    s.belief.probabilities = np.full((2, 2), 0.25)
    inputs.update(probes=("N", "T"), partitions={"N": ((0.0,),), "T": ((0.0,),)})

    def predict(obs, pred, a):
        assert (pred, a) in ((0, "N"), (1, "T"))
        means = [-50, -50, 50, 50] if a == "N" else [-50, 50, -50, 50]
        return np.array(means).reshape(2, 2, 1), pred + 1

    def leaf(pred):
        assert pred == 2
        return Vectors(np.eye(4), np.full((4, 4), 2.0))

    inputs["model"].predict_from = predict
    inputs["terminal_model"] = leaf
    rho, psi = runner["solve_fixed_rate"](inputs, [s], ("N", "T"))
    print("E", rho, psi(rho))
    assert abs(rho - 1 / 3.5) < tol and abs(psi(rho)) < tol
    with pytest.raises(ValueError):
        runner["solve_fixed_rate"](inputs, [s], ("N", "T", "N"))


@pytest.mark.archived_transport
def test_real_pairing_and_joint_values(tmp_path):
    cfg = Path("configs/wb19b-costly.json")
    report = runner["run"](cfg, tmp_path)
    data = report["config"]
    rows = {p["name"]: p["per_workpiece"] for p in report["policies"]}
    for cohort in zip(*rows.values(), strict=True):
        assert (
            len(
                {
                    (r["scenario_id"], *r["audit_truth"], r["incoming_damage"])
                    for r in cohort
                }
            )
            == 1
        )
        for r in cohort:
            h = r["history"]
            assert len(h) == 1 + r["probe_count"]
            assert h[-1]["kind"] in ("GRASP", "DIVERT")
            assert abs(sum(a["seconds"] for a in h) + 4 - r["duration"]) < tol
            if r["outcome"] == "DROP":
                assert r["final_damage"] == 1 and r["reward"] == 0.05
    for r in rows["fixed-both"]:
        assert [a["kind"] for a in r["history"][:-1]] == ["NORMAL", "TRACTION"]
        assert abs(sum(a["seconds"] for a in r["history"][:-1]) - 2.76) < tol
        assert r["normal_exposure"] > 0 and r["abrasion_exposure"] > 0
    inputs = runner["build_inputs"](data, Path(data["transport_artifact"]))
    s = runner["initial_states"](inputs)[0]
    pred = s.prediction
    for a in (inputs["probes"][0], inputs["probes"][2]):
        _, pred = inputs["model"].predict_from(s.observed, pred, a)
    model = inputs["terminal_model"]
    v = model(pred)
    # Independent direct group reduction, including all variable-size cells.
    art = json.loads(Path(data["transport_artifact"]).read_text())
    errors = []
    for g, action in enumerate(model.rows):
        for h, group in enumerate(action):
            k, mu = divmod(h, 5)
            raw = [
                r
                for r in art["records"]
                if r["cell"]
                == [
                    data["grid"]["stiffness"][k],
                    data["grid"]["friction"][mu],
                    data["grasp_forces"][g],
                ]
            ]
            assert len(raw) == len(group)
            prior = pred.normal[k, mu] + 10 * pred.abrasion[k, mu]
            direct = [
                0.05
                if r["outcome"] == "DROP"
                else np.interp(prior + r["normal"] + 10 * r["work"], *model.tables[k])
                - 0.8 * (r["outcome"] == "FAILED")
                for r in raw
            ]
            errors.extend(
                [
                    abs(np.mean(direct) - v.reward[g + 1, h]),
                    abs(np.mean([r["duration"] for r in raw]) - v.seconds[g + 1, h]),
                ]
            )
    print("joint", max(errors))
    assert max(errors) < tol


@pytest.mark.archived_transport
def test_bank_portability(monkeypatch):
    from dataclasses import replace

    from adaptive_grasping.scenarios import BankSpec

    data = json.loads(Path("configs/wb19b-short.json").read_text())
    sample = BankSpec.sample
    delta = 1e-18

    def shifted(self, index):
        s = sample(self, index)
        x, y, z = s.position
        return (
            replace(s, position=(x + delta, y, z))
            if self.namespace == "characterization"
            else s
        )

    monkeypatch.setattr(BankSpec, "sample", shifted)
    runner["build_inputs"](data, Path(data["transport_artifact"]))
    delta = 1e-7
    with pytest.raises(ValueError, match="roundoff"):
        runner["build_inputs"](data, Path(data["transport_artifact"]))
