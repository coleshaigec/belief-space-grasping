from dataclasses import asdict
from pathlib import Path

import pytest

from adaptive_grasping.scenarios import BankSpec, Population, identity, write_json
from experiments import research_demo, research_paper, research_runs, wb111
from experiments.research_characterization import verify


def test_demo_replays_paired_evaluation_with_separate_calibration(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for out in (a, b):
        research_demo.run(out, 504, 505, 4, 6)
    assert (a / "demo.json").read_bytes() == (b / "demo.json").read_bytes()
    manifest = research_runs.checked_run(a)
    assert manifest["status"] == "completed" and manifest["synthetic"] is True
    assert {
        n: (v["seed"], v["count"]) for n, v in manifest["scenario_banks"].items()
    } == {"calibration": (504, 4), "evaluation": (505, 6)}
    assert (
        identity(research_runs.read(a / "synthetic-transport.json"))
        == manifest["transport_digest"]
    )
    immediate, adaptive = research_runs.read(a / "demo.json")["policies"]
    assert [r["scenario_id"] for r in immediate["arrivals"]] == [
        r["scenario_id"] for r in adaptive["arrivals"]
    ]
    for p in (immediate, adaptive):
        assert abs(p["calibration_residual"]) < 1e-10
        assert all(r["grasp_force_N_per_jaw"] in (1.0, 1.5) for r in p["arrivals"])
    assert all(not r["readings"] for r in immediate["arrivals"])
    assert all(
        r["readings"] and r["posterior"] != r["prior"] for r in adaptive["arrivals"]
    )


def test_run_lifecycle_protects_failed_incomplete_and_unowned_paths(tmp_path):
    root = tmp_path.resolve()
    original = root / "legacy"
    original.mkdir()
    (original / "ledger.json").write_text("original")
    with pytest.raises(FileNotFoundError):
        research_runs.cleanup(root, original.name)
    assert (original / "ledger.json").read_text() == "original"
    for name in ("../legacy", str(original)):
        with pytest.raises(ValueError, match="directory name"):
            research_runs.cleanup(root, name)
    owned = root / "owned"
    with research_runs.execution(owned, "demo", "demonstration"):
        with pytest.raises(ValueError, match="state"):
            research_runs.checked_run(owned)
        with pytest.raises(ValueError, match="state"):
            research_runs.cleanup(root, owned.name)
        (owned / "record").write_text("generated")
    with (
        pytest.raises(FileExistsError),
        research_runs.execution(owned, "demo", "demonstration"),
    ):
        pytest.fail("Existing run was overwritten")
    (owned / "added").mkdir()
    with pytest.raises(ValueError, match="inventory"):
        research_runs.cleanup(root, owned.name)
    (owned / "added").rmdir()
    linked = root / "linked"
    linked.symlink_to(owned, target_is_directory=True)
    with pytest.raises(ValueError, match="linked"):
        research_runs.cleanup(root, linked.name)
    research_runs.cleanup(root, owned.name)
    assert not owned.exists()
    for error, expected in (
        (RuntimeError("test"), "failed"),
        (KeyboardInterrupt(), "interrupted"),
    ):
        incomplete = root / expected
        with (
            pytest.raises(type(error)),
            research_runs.execution(incomplete, "experiment", "research"),
        ):
            (incomplete / "row").write_text("partial")
            raise error
        assert research_runs.read(incomplete / "execution.json")["status"] == expected
        with pytest.raises(ValueError, match="state"):
            research_runs.analyze(root / "analysis", [incomplete])
        research_runs.cleanup(root, incomplete.name)
        assert not incomplete.exists()


def test_verify_transport_cross_checks_digest_coverage_and_counts(tmp_path):
    config = research_runs.read(Path("configs/transport17.json"))
    pop = Population.parse(config["population"])
    bank = BankSpec(pop, "characterization", 1718, 1)
    scenario = asdict(bank.sample(0))
    cell = [1000, 0.4, 1.5]
    artifact = {
        "domain": {
            "population": asdict(pop),
            "grid": dict(
                zip(
                    ("stiffness", "friction", "force"), ([v] for v in cell), strict=True
                )
            ),
            "opening": 0.06,
            "min_z": 0.05,
            "dt": 0.00025,
            "implementation": "mock",
            "apparatus": "mock",
            "cradle": {"height": 0.0062},
            "mesh": "mock",
            "protocol": "mock",
            "outcome_definition": "mock",
            "work_definition": "mock",
        },
        "source": "calibration",
        "schema": "population-joint-v1",
        "complete": True,
        "synthetic": False,
        "namespace": "characterization",
        "bank_id": identity({"metadata": bank.metadata, "scenarios": [scenario]}),
        "seed": bank.seed,
        "trial_ids": [scenario["scenario_id"]],
        "records": [
            {
                "cell": cell,
                "id": scenario["scenario_id"],
                "history": [],
                "x": 0,
                "outcome": "SUCCESS",
                "normal": 0.1,
                "work": 0.01,
                "simulated": 3.75,
                "duration": 4.0,
                "diagnostics": {"returned": True},
            }
        ],
        "counts": [{"cell": cell, "N": 1, "B": 0, "p_fail": 0}],
        "routes": research_runs.read(Path("configs/approved-routes-wb18b.json")),
    }
    path = tmp_path / "transport.json"
    write_json(path, artifact)
    pin = identity(artifact)
    assert verify(path, pin)["counts"][0]["N"] == 1
    artifact["counts"][0]["B"] = 1
    write_json(path, artifact)
    with pytest.raises(ValueError, match="corrupt transport"):
        verify(path, pin)
    with pytest.raises(ValueError, match="failure count"):
        verify(path, identity(artifact))
    artifact["records"].clear()
    write_json(path, artifact)
    with pytest.raises(ValueError, match="coverage"):
        verify(path, identity(artifact))


def test_frozen_campaign_plan_does_not_execute(tmp_path, capsys):
    output = tmp_path / "unused"
    research_paper.campaign(output, None, ["B1F25"], 2, False)
    assert "B1F25 configs/wb111/B1F25.json 128 512" in capsys.readouterr().out
    assert not output.exists()
    with pytest.raises(ValueError, match="unique treatment"):
        research_paper.campaign(output, None, ["B1F25", "B1F25"], 2, False)


@pytest.mark.archived_transport
def test_bounded_wb111_direct_equivalence_and_aggregation(tmp_path):
    path = research_runs.config_path("wb111/B1F25")
    options = {
        "calibration_count": 2,
        "evaluation_count": 4,
        "calibration_seed": 117031,
        "evaluation_seed": 117032,
    }
    cfg = research_runs.resolve_treatment(path, overrides=options)
    assert (cfg["calibration"]["seed"], cfg["calibration"]["count"]) == (117031, 2)
    assert (cfg["evaluation"]["seed"], cfg["evaluation"]["count"]) == (117032, 4)
    direct, run = tmp_path / "direct", tmp_path / "wrapped"
    wb111.run(cfg, direct)
    research_runs.run_treatment(run, path, cfg, "research")

    def load_without_timing(folder):
        data = research_runs.read(folder / research_runs.LEDGER)
        del data["elapsed_seconds"]
        for obj in data["inventory"] + data["policies"]:
            obj.pop("seconds")
            obj.pop("runtime_seconds", None)
        return data

    assert load_without_timing(direct) == load_without_timing(run / "evaluation")
    calibration = research_runs.read(run / "calibration.json")
    assert len(calibration["candidates"]) == 21
    research_runs.analyze(tmp_path / "summary", [run])
    assert len((tmp_path / "summary/summary.csv").read_text().splitlines()) == 6
    assert len((tmp_path / "summary/paired.csv").read_text().splitlines()) == 5
    amended = research_runs.read(run / "evaluation" / research_runs.LEDGER)
    amended["policies"][1]["per_workpiece"].reverse()
    with pytest.raises(ValueError, match="evaluation scenarios"):
        research_runs.validate_ledger(amended, cfg)
