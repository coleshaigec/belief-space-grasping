#!/bin/bash
set -euo pipefail
umask 077
mode=$1 run=$2 tasks=$3 cap=$4 wall=$5
[[ $mode == work || $mode == merge ]]
[[ $run =~ ^[a-zA-Z0-9_-]+$ && $tasks =~ ^[1-9][0-9]*$ && $cap =~ ^[1-9][0-9]*$ ]]
(( cap <= tasks ))
sha256sum -c image.sha256
cd "$run/input"
sha256sum -c inputs.sha256
bank=$(sha256sum bank.json | cut -d' ' -f1)
cd ../..
opts=()
if [[ $mode == work ]]; then opts=(-t "1-$tasks" -tc "$cap"); fi
if [[ $run == next10 ]]; then
    [[ ${STAGE_A_JOB:-} =~ ^[1-9][0-9]*$ ]]
    opts+=(-hold_jid "$STAGE_A_JOB")
fi
date +%s
qsub -P "${PROJECT:?}" -N "wb15$mode" -l "h_rt=$wall" "${opts[@]}" scc/job.sh "$mode" "$run" "$bank" "$tasks" "$(cut -d' ' -f1 image.sha256)"
