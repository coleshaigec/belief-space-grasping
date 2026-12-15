#!/usr/bin/env bash
set -euo pipefail

image=$1
platform=$2
out=$3
flags=(--pull never --network none --cap-drop ALL)
if [[ -n "$platform" ]]; then
    flags+=(--platform "$platform")
    test "$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image")" = "$platform"
fi

mkdir -p "$(dirname "$out")"
mkdir "$out"
container=$(docker create "${flags[@]}" "$image")
trap 'docker rm -f "$container" >/dev/null' EXIT

# Exercise the image defaults with no command arguments or mounts.
test "$(docker inspect --format '{{len .Mounts}}' "$container")" = 0
test "$(docker inspect --format '{{.Config.User}}' "$container")" = 65532:65532
docker start --attach "$container"
test "$(docker inspect --format '{{.State.ExitCode}}' "$container")" = 0
docker cp "$container:/app/results/demo/." "$out"
revision=$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image")

uv run --locked python - "$out" "$revision" <<'PY'
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
manifest = json.loads((out / "execution.json").read_text())
report = json.loads((out / "demo.json").read_text())
mock = json.loads((out / "synthetic-transport.json").read_text())
assert manifest["status"] == "completed" and manifest["profile"] == "demonstration"
assert manifest["git_revision"] == (sys.argv[2] or None)
assert report["synthetic"] is True and mock["synthetic"] is True
immediate, adaptive = report["policies"]
assert (immediate["name"], adaptive["name"]) == ("immediate", "adept")
assert len(immediate["arrivals"]) == len(adaptive["arrivals"]) == 16
assert [r["scenario_id"] for r in immediate["arrivals"]] == [
    r["scenario_id"] for r in adaptive["arrivals"]
]
assert all(not r["readings"] for r in immediate["arrivals"])
assert any(r["readings"] and r["posterior"] != r["prior"] for r in adaptive["arrivals"])
assert all(
    r["grasp_force_N_per_jaw"] in (1.0, 1.5)
    for policy in (immediate, adaptive) for r in policy["arrivals"]
)
print("Default demo completed with paired scenarios, Bayesian updates and persisted outputs.")
PY

docker run --rm --read-only "${flags[@]}" \
    --entrypoint python "$image" -c '
import importlib.util, os, shutil
from pathlib import Path

assert os.getuid() == os.getgid() == 65532
for name in ("uv", "node", "git"):
    assert shutil.which(name) is None, name
for name in ("pytest", "ruff", "pyright"):
    assert importlib.util.find_spec(name) is None, name
for name in ("outputs", "data", ".git", ".github", ".aws", ".codex", "tests", ".cache", ".env"):
    assert not Path("/app", name).exists(), name
assert not any(
    p.suffix in {".zip", ".pem", ".key", ".sif"}
    for p in Path("/app").rglob("*") if not p.is_relative_to("/app/.venv")
)
assert not any(Path("/app/results").iterdir())
print("Research image runs as UID 65532 with no archived data, credentials or development tools.")
'
