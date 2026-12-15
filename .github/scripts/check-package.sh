#!/usr/bin/env bash
set -euo pipefail

scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

uv build --no-sources --out-dir "$scratch/dist"
uv export --locked --no-default-groups --no-emit-project --format requirements-txt     --output-file "$scratch/runtime.txt" >/dev/null
uv venv --python 3.12 "$scratch/venv"
uv pip sync --python "$scratch/venv/bin/python" --require-hashes "$scratch/runtime.txt"
wheels=("$scratch"/dist/*.whl)
test "${#wheels[@]}" -eq 1
uv pip install --python "$scratch/venv/bin/python" --no-deps "${wheels[0]}"
uv pip check --python "$scratch/venv/bin/python"

cd "$scratch"
export MUJOCO_GL=disable
"$scratch/venv/bin/adaptive-grasping" --steps 5
"$scratch/venv/bin/python" -m adaptive_grasping --steps 5
