"""One immutable bank per output directory. Run from /app in the SIF."""

import hashlib
import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path


def encode(value):
    return json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def publish(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent) as f:
        f.write(encode({"data": value, "sha256": digest(encode(value))}))
        f.flush()
        os.fsync(f.fileno())
        os.link(f.name, path)


def physical(params):
    from importlib import import_module

    run = import_module("qualify").run

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state = run(root, "trial", detail=False, **params)
        return {
            "summary": json.loads((root / "trial.json").read_bytes()),
            "final": state.tolist(),
        }


def process(raw, expected, out, count, task, evaluate=physical):
    if digest(raw) != expected or count < 1 or not 0 <= task <= count:
        raise ValueError("invalid bank digest or partition")
    bank = json.loads(raw)
    trials = bank["trials"]
    ids = [t["id"] for t in trials]
    if (
        count > len(ids)
        or len(set(ids)) != len(ids)
        or not all(isinstance(i, str) and i for i in ids)
    ):
        raise ValueError("invalid trial IDs or empty partition")
    if bank["kind"] != "wb14-diagnostic" and evaluate is physical:
        raise ValueError("requires an approved evaluator")
    identity = {"bank": expected, "count": count, "image": bank["image"]}
    manifest = out / "manifest.json"
    if task:
        try:
            publish(manifest, identity)
        except FileExistsError:
            pass
    if json.loads(manifest.read_bytes()) != {
        "data": identity,
        "sha256": digest(encode(identity)),
    }:
        raise ValueError("incompatible resume")
    paths = [out / f"part-{i % count + 1}-{i}.json" for i in range(len(ids))]
    if not task and any(out.glob("invalid-*")):
        raise ValueError("Invalid trials prevent aggregation")
    if not task and set(out.glob("part-*")) != set(paths):
        raise ValueError("missing or unexpected shards")
    records = []
    for i in range(task - 1 if task else 0, len(ids), count if task else 1):
        path = paths[i]
        key = dict(**identity, index=i, id=ids[i])
        invalid = out / f"invalid-{i % count + 1}-{i}.json"
        if task and invalid.exists():
            attempt = json.loads(invalid.read_bytes())
            if (
                path.exists()
                or attempt["data"]["key"] != key
                or digest(encode(attempt["data"])) != attempt["sha256"]
            ):
                raise ValueError("Conflicting or corrupt invalid attempt")
            continue
        if task and not path.exists():
            start = time.monotonic()
            try:
                result = evaluate(trials[i]["params"])
                if not isinstance(result, dict) or not result:
                    raise ValueError("empty result")
            except (ValueError, ArithmeticError, RuntimeError) as exc:
                if bank["kind"] != "characterization":
                    raise
                publish(
                    invalid,
                    {
                        "key": key,
                        "params": trials[i]["params"],
                        "seconds": time.monotonic() - start,
                        "error": type(exc).__name__,
                        "message": str(exc),
                        "trace": traceback.format_exc(),
                    },
                )
                continue
            publish(
                path,
                {"key": key, "result": result, "seconds": time.monotonic() - start},
            )
        envelope = json.loads(path.read_bytes())
        data = envelope["data"]
        if (
            digest(encode(data)) != envelope["sha256"]
            or data["key"] != key
            or not data["result"]
            or data["seconds"] < 0
        ):
            raise ValueError("invalid record")
        records.append(data)
    if not task:
        publish(out / "aggregate.json", records)
    return records


if __name__ == "__main__":
    sys.path.insert(0, "/app/experiments/volumetric")
    raw = Path("/input/bank.json").read_bytes()
    if json.loads(raw)["image"] != sys.argv[4]:
        raise ValueError("image mismatch")
    process(raw, sys.argv[1], Path("/output"), int(sys.argv[2]), int(sys.argv[3]))
