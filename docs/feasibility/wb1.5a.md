# WB1.5a | SCC deployment, 12 December 2026

The private deployment lives at /projectnb/trialscc/cshaigec/wb15a-e80039b on SCC. The researcher owns the authenticated SSH master. Use BatchMode and fail closed if that master expires. To establish a new master interactively if necessary, use `ssh -M -N -S "$HOME/.ssh/control/%C" cshaigec@scc1.bu.edu` in a separate terminal.

## Resource decision

Membership only trialscc. No jobs initially or finally. Grid Engine accepted validation and actual jobs despite the general [trial guidance](https://www.bu.edu/tech/support/research/account-management/trial-account/). Enabled project rule limits each user to 32 slots. Global configuration gives max_u_jobs 10000, max_aj_tasks 75000 and max_aj_instances 2000. These are ceilings. Fair share and queue availability govern dispatch. Shared project free space fell from 88.80 to 87.97 GB with 18,939,486 file entries remaining. Home soft quota 10 GB. SIF 417 MB and private archive 427 MB retained in project storage.

Neither the project allocation, balance, exact node rates nor billed debits were visible. Ask the project contact for current [allocation and billing](https://www.bu.edu/tech/support/research/account-management/manage-project/) before any production decision. No assumption of a standard initial allocation. The illustrative rate below uses BU's common shared rate of 1 SU per occupied core-hour.

## Rebuild and audit

Original source e80039bac779f3e2ed1d07e7b08f44b72694a4f7. To recreate the build from that clean revision in a temporary directory, run from the repository root.

```bash
d=$(mktemp -d)
git archive e80039bac779f3e2ed1d07e7b08f44b72694a4f7 | tar -xf - -C "$d"
(
cd "$d"
{ cat Dockerfile; cat <<'END'

RUN uv sync --locked --no-editable --group dev
COPY tests ./tests
COPY experiments ./experiments
COPY config.yaml Makefile ./
END
} | docker build --platform linux/amd64 -t ek505:wb15a-e80039b -f - .
)
make smoke-container PLATFORM=linux/amd64 IMAGE=ek505:wb15a-e80039b
```

See outputs/wb15a/deployment.txt for exact original archive transfer and conversion on scc-i01 using scratch, hashes and reconnaissance. Use a fresh private destination for any rebuild and record its new digest. No public registry. Plain Singularity avoids binding host /usr/local over the image Python. The job binds only the specified input and output explicitly, with clean environment, isolated temporary space, single-thread BLAS and disabled GL. Singularity CE 4.5.1, x86_64, Python 3.12.16, MuJoCo 3.17.0, NumPy 2.5.5 and pytest 9.2.0.

Historical submissions in the deployment directory, already completed. Do not repeat.

```bash
qsub -P trialscc -N wb15qual -l h_rt=00:05:00 scc/job.sh qualify qualify
PROJECT=trialscc bash scc/submit.sh work bench 4 4 00:04:00
```

## Measurements

* 9228522 waited 114 s, occupied one slot for 35 s and exited 0. Headless import and 77 baseline tests passed in the image (pytest 12.72 s). WB1.4 P loop 13.9705 s. Expected native flex warnings precede external bond forces.
* Run `.venv/bin/python scc/compare.py` with outputs/ek505-wb1.4-review.zip present. Aligned timing and action indices, P duration 2.75 s, no abort on either system. Maximum absolute left/right reaction differences 5.30e-13/5.20e-13 N, support 1.49e-10 N. Ln changed by +2.22e-16 s and Ls by +1.49e-17 J. Terminal COM maximum component difference 9.53e-15 m. Maximum numerical difference across the mixed-unit final vector 2.41e-13. No observed behavioral change. This is numerical replay evidence only.
* 9228570 waited 26 s. Four single-slot tasks ran 48, 45, 45 and 48 s with zero exits. First container invocation through Python readiness took 0.692, 0.688, 0.346 and 0.370 s including interpreter startup. Each worker repeated the same four WB1.4 diagnostics (P, low-friction loss and two traction cases). IDs represent timing replicates of synthetic evaluation seed 505 sample 0. These are not independent research draws. Mean 11.388 s per call including first import and output, range 8.736–15.825 s. Low-friction abort is physical behavior. Local merge verified 16/16 checksums and identities and one distinct terminal vector per group. Remote merge was skipped to save resources.
* Maximum requested 1260 core-seconds. Actual 221/3600 = 0.06139 core-hours including 0.05167 for the array, estimated 0.06139 SU at unit rate. For N similar trials in groups of four, approximate occupied core-hours 186 N / (16 × 3600), multiply by applicable rate for SU. With four concurrent workers, about 48 ceil(N/16) seconds plus queue delays and aggregation. Different protocols, contention and task lengths can change this substantially. No production total or recommendation without approved N, evaluator, rate and balance.

## Launch only after researcher approval

No production terminal classifier or approved bank was supplied. The separate approved.py adapter is locally fixture-tested only. It requires trusted researcher-reviewed evaluator.py implementing evaluate(params) returning a nonempty JSON object for a completed observation and raising on infrastructure failure or incomplete execution. The evaluator must enforce the approved scientific schema and provenance. The transport aggregate is an ordered set of records, not a validated probability tensor.

Use an immutable bank.json with kind "characterization", synthetic false, image equal to the SIF SHA256, evaluator_sha256 and driver_sha256 equal to the hashes of evaluator.py and scc/shard.py, and a nonempty trials list of unique string id and params objects. Include the effective configuration, protocol, outcome version, scenario identity, characterization namespace and seed provenance in bank and parameters as appropriate. Keep evaluation independent and economic settings separate. Never relabel the diagnostic fixtures.

Set RUN to a fresh alphanumeric run name. Place approved bank.json and evaluator.py in a local directory named by APPROVED. From the local repository root run the following after review.

```bash
set -eo pipefail
[[ $RUN =~ ^[a-zA-Z0-9_-]+$ ]]
remote() { ssh -o BatchMode=yes -o ProxyCommand=false -S "$HOME/.ssh/control/%C" cshaigec@scc1.bu.edu "$@"; }
base=/projectnb/trialscc/cshaigec/wb15a-e80039b
tar -cf - scc/approved.py scc/shard.py -C "$APPROVED" bank.json evaluator.py |
  remote "set -e; umask 077; cd $base; mkdir $RUN $RUN/input $RUN/output; cd $RUN/input; tar -xf -; mv scc/approved.py shard.py; mv scc/shard.py driver.py; sha256sum bank.json *.py > inputs.sha256; chmod 400 *.*; chmod 500 ."
ssh -t -o BatchMode=yes -o ProxyCommand=false -S "$HOME/.ssh/control/%C" cshaigec@scc1.bu.edu "cd $base && bash -i"
```

On SCC set RUN again and export PROJECT, TASKS, CAP, WALL and MERGE_WALL to approved values (wall times HH:MM:SS). Keep CAP within available slots, TASKS no larger than trial count. Each one-based task owns zero-based indices congruent to task minus one modulo TASKS. File names include task and index. Submission checks hashes. Never change inputs or image in place.

```bash
bash scc/submit.sh work "$RUN" "$TASKS" "$CAP" "$WALL"
qstat -u "$USER"
qstat -j "$JOB_ID"
qacct -j "$JOB_ID"
```

Set JOB_ID from qsub output before using qstat -j. Set MERGE_ID similarly after the merge submission. Inspect logs and accounting after dispatch. Only after all workers exit, explicitly authorize any resume using the identical work command. Valid completed records are skipped. Atomic hard links prevent replacement. Corrupt or unexpected records require investigation. After successful completion run once and monitor the new job ID.

```bash
bash scc/submit.sh merge "$RUN" "$TASKS" 1 "$MERGE_WALL"
qstat -u "$USER"
qacct -j "$MERGE_ID"
sha256sum "$RUN/output/aggregate.json"
```

Merge checks exact partition coverage, record identity and checksums before publishing. Allow memory for all records on one node. No automatic retries. Local verification used UV_CACHE_DIR=/private/tmp/ek505-wb15a-cache UV_OFFLINE=1 make check. See outputs/wb15a/verify.txt.
