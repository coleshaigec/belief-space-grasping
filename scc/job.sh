#!/bin/bash
#$ -S /bin/bash
#$ -cwd
#$ -j y
#$ -r n
set -euo pipefail
umask 077
test "${NSLOTS:-1}" = 1
mode=$1
run=$2
echo "start $(date +%s.%N) $(hostname) $JOB_ID ${SGE_TASK_ID:-none}"
export SINGULARITYENV_MPLCONFIGDIR=/tmp/mpl SINGULARITYENV_MUJOCO_GL=disable
export SINGULARITYENV_OPENBLAS_NUM_THREADS=1 SINGULARITYENV_OMP_NUM_THREADS=1
export SINGULARITYENV_PYTHONPATH=/app/experiments/volumetric
container() {
    singularity exec --cleanenv --contain --pwd /app \
      -B "$PWD/$run/input:/input:ro,$PWD/$run/output:/output:rw" \
      "$PWD/image.sif" /app/.venv/bin/python "$@"
}
if [[ $mode == qualify ]]; then
    container -c 'import sys,platform,mujoco,numpy,pytest; print(sys.version,platform.machine(),mujoco.__version__,numpy.__version__,pytest.__version__)'
    container -m pytest -p no:cacheprovider -q tests/
    container -c 'from qualify import run; from pathlib import Path; run(Path("/output"),"P")'
else
    task=${SGE_TASK_ID:-undefined}
    if [[ $mode == merge ]]; then task=0; else [[ $mode == work && $task =~ ^[1-9][0-9]*$ ]]; fi
    echo "init $(date +%s.%N)"
    container -c 'import time; print("ready",time.time())'
    container /input/shard.py "$3" "$4" "$task" "$5"
fi
echo "end $(date +%s.%N)"
