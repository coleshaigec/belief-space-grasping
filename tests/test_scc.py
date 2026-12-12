from collections.abc import Callable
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
