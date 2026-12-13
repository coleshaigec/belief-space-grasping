import json
from collections.abc import Callable
from pathlib import Path
from runpy import run_path

import pytest

module = run_path("scc/shard.py")
digest, encode, process = (module[k] for k in ("digest", "encode", "process"))


def test_partition(tmp_path):
    trials = [{"id": str(i), "params": {"x": i}} for i in range(11)]
    raw = encode({"kind": "synthetic", "image": "fixture", "trials": trials})

    def work(task, evaluate: Callable = dict):
        return process(raw, digest(raw), tmp_path, 4, task, evaluate)

    work(2)
    work(2, lambda _: pytest.fail("recomputed"))
    with pytest.raises(ValueError):
        work(0)
    for i in (4, 1, 3):
        work(i)
    assert [r["result"]["x"] for r in work(0)] == list(range(11))
    extra = tmp_path / "part-copy"
    extra.touch()
    with pytest.raises(ValueError):
        work(0)
    extra.unlink()
    (tmp_path / "part-1-0.json").write_text("{}")
    with pytest.raises(KeyError):
        work(1)
    with pytest.raises(ValueError):
        process(raw, "bad", tmp_path, 4, 1, dict)
    duplicate = encode({"trials": trials * 2})
    with pytest.raises(ValueError):
        process(duplicate, digest(duplicate), tmp_path, 4, 1, dict)


def test_incomplete_and_checksum(tmp_path):
    raw = encode(
        {
            "kind": "synthetic",
            "image": "test",
            "trials": [{"id": "a", "params": {"a": 1}}],
        }
    )
    with pytest.raises(ValueError):
        process(raw, digest(raw), tmp_path, 1, 1, lambda _: {})
    assert not list(tmp_path.glob("part-*"))
    process(raw, digest(raw), tmp_path, 1, 1, dict)
    path = tmp_path / "part-1-0.json"
    path.write_bytes(path.read_bytes().replace(b'"a":1', b'"a":2'))
    with pytest.raises(ValueError, match="invalid record"):
        process(raw, digest(raw), tmp_path, 1, 0, dict)


def test_approved_dispatch(tmp_path):
    from pathlib import Path

    dispatch = run_path("scc/approved.py")["dispatch"]
    driver = Path("scc/shard.py").read_bytes()
    adapter = b"def evaluate(params): return params"
    (tmp_path / "driver.py").write_bytes(driver)
    (tmp_path / "evaluator.py").write_bytes(adapter)
    bank = {
        "kind": "characterization",
        "synthetic": True,
        "image": "fixture",
        "driver_sha256": digest(driver),
        "evaluator_sha256": digest(adapter),
        "trials": [{"id": "test-only", "params": {"x": 1}}],
    }

    def run(task):
        raw = encode(bank)
        (tmp_path / "bank.json").write_bytes(raw)
        return dispatch(tmp_path, tmp_path, digest(raw), 1, task, "fixture")

    with pytest.raises(ValueError):
        run(1)
    bank["synthetic"] = False
    run(1)
    assert run(0)[0]["result"] == {"x": 1}
    (tmp_path / "evaluator.py").write_bytes(b"changed")
    with pytest.raises(ValueError):
        run(1)


def test_characterization_reconciliation_checksums(tmp_path):
    reconciliation = run_path("scc/reconcile_characterization.py")
    encode = reconciliation["encode"]
    verify_envelope = reconciliation["verify_envelope"]

    data = {"key": {"index": 0}, "result": {"outcome": "SUCCESS"}}
    path = tmp_path / "record.json"
    path.write_text(
        json.dumps(
            {
                "data": data,
                "sha256": reconciliation["hashlib"].sha256(encode(data)).hexdigest(),
            }
        )
    )
    assert verify_envelope(path) == data

    path.write_text(json.dumps({"data": data, "sha256": "0" * 64}))
    with pytest.raises(ValueError, match="Corrupt embedded checksum"):
        verify_envelope(path)


def test_characterization_joint_counts_and_normalization():
    reconciliation = run_path("scc/reconcile_characterization.py")
    records = [
        {
            "result": {
                "cell": [500, 0.2, 0.5],
                "outcome": outcome,
                "normal": normal,
                "work": work,
                "simulated": 2.75,
            }
        }
        for outcome, normal, work in (
            ("SUCCESS", 0.1, 0.01),
            ("FAILED", 0.2, 0.02),
            ("DROP", 0.3, 0.03),
        )
    ]
    counts = reconciliation["joint_counts"](records)
    cell = counts[(500, 0.2, 0.5)]
    assert dict(cell) == {"SUCCESS": 1, "FAILED": 1, "DROP": 1}
    assert sum(cell.values()) == 3
    assert cell["SUCCESS"] / 3 == pytest.approx(1 / 3)
    assert cell["FAILED"] / 3 + cell["DROP"] / 3 + cell["SUCCESS"] / 3 == pytest.approx(
        1
    )


def test_variable_length_empirical_cells():
    reconciliation = run_path("scc/reconcile_characterization.py")
    records = [
        {"result": {"cell": [500, 0.2, 0.5], "outcome": "SUCCESS"}},
        {"result": {"cell": [500, 0.2, 0.5], "outcome": "SUCCESS"}},
        {"result": {"cell": [500, 0.2, 0.5], "outcome": "FAILED"}},
        {"result": {"cell": [500, 0.2, 0.5], "outcome": "DROP"}},
    ]
    counts = reconciliation["joint_counts"](records)
    a = counts[(500, 0.2, 0.5)]
    assert dict(a) == {"SUCCESS": 2, "FAILED": 1, "DROP": 1}
    assert a["SUCCESS"] / sum(a.values()) == pytest.approx(0.5)
    assert a["FAILED"] / sum(a.values()) == pytest.approx(0.25)
    assert a["DROP"] / sum(a.values()) == pytest.approx(0.25)

    records_b = [
        {"result": {"cell": [500, 0.2, 0.75], "outcome": "SUCCESS"}},
        {"result": {"cell": [500, 0.2, 0.75], "outcome": "DROP"}},
    ]
    b = reconciliation["joint_counts"](records_b)[(500, 0.2, 0.75)]
    assert b["SUCCESS"] / sum(b.values()) == pytest.approx(0.5)
    assert b["FAILED"] / sum(b.values()) == pytest.approx(0.0)
    assert b["DROP"] / sum(b.values()) == pytest.approx(0.5)


def test_production_runner_template_rejects_missing_values(tmp_path):
    runner = run_path("experiments/production_experiment.py")
    config = tmp_path / "template.json"
    config.write_text(Path("configs/production-experiment-template.json").read_text())
    with pytest.raises(ValueError, match="is required"):
        # The loader validates null required values before external execution.
        runner["load_config"](config)


def test_calibration_namespace_preserves_existing_stream_identity():
    from adaptive_grasping.scenarios import BankSpec, Population

    cfg = json.loads(Path("configs/transport17.json").read_text())
    pop = Population.parse(cfg["population"])
    characterization = BankSpec(pop, "characterization", 1718, 20, False)
    evaluation = BankSpec(pop, "evaluation", 1718, 20, False)
    calibration = BankSpec(pop, "calibration", 1718, 20, False)
    assert characterization.sample(0).scenario_id != evaluation.sample(0).scenario_id
    assert characterization.sample(0).scenario_id != calibration.sample(0).scenario_id
    assert evaluation.sample(0).scenario_id != calibration.sample(0).scenario_id
    assert calibration.sample(0) == calibration.sample(0)


@pytest.mark.archived_transport
def test_production_runner_real_artifact_engineering_end_to_end(tmp_path):
    runner = run_path("experiments/production_experiment.py")
    report = runner["run"](
        Path("configs/production-verification-wb19av.json"),
        tmp_path,
    )
    assert report["transport_digest"] == (
        "11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4"
    )
    assert report["transport_artifact_schema"] == "population-joint-v1-r1"
    assert abs(report["terminal_only_residual"]) <= 1e-12
    assert abs(report["adaptive_residual"]) <= 1e-12
    assert len(report["policies"]) == 3
    for policy in report["policies"]:
        assert policy["workpieces"] == 4
        assert policy["probe_count_total"] == sum(
            row["probe_count"] for row in policy["per_workpiece"]
        )
