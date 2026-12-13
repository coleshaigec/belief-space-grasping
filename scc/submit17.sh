#!/bin/bash
# One approved submission per run directory. No retry or remote merge.
set -euo pipefail
umask 077
case "$1" in
 repair) tasks=1; cap=1; seconds=180; wall=00:03:00 ;;
 pilot) tasks=4; cap=4; seconds=300; wall=00:05:00 ;;
 first10|next10) tasks=150; cap=16; seconds=480; wall=00:08:00 ;;
 principal) tasks=150; cap=16; seconds=900; wall=00:15:00 ;;
 *) exit 2 ;;
esac
[[ ${2:-} =~ ^[1-9][0-9]*$ && ${3:-} =~ ^[0-9a-f]{64}$ ]]
(( tasks*seconds <= $2 && tasks*seconds <= 135000 ))
echo "$3  $1/input/bank.json" | sha256sum -c -
python3 - "$1" "$tasks" "$cap" "$seconds" <<'PY'
import json,sys
from pathlib import Path
mode=sys.argv[1]
b=json.loads(Path(mode+"/input/bank.json").read_text())
if b["mode"]!=mode or b["image"]!=Path("image.sha256").read_text().split()[0] or [b["limits"][k] for k in ("tasks","cap","seconds")]!=list(map(int,sys.argv[2:])):
    raise SystemExit("schedule mismatch")
PY
mkdir "$1/submission-reserved"
PROJECT=trialscc bash scc/submit.sh work "$1" "$tasks" "$cap" "$wall"
