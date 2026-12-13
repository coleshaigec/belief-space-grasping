# WB1.7b proposed deployment and launch

**Unexecuted instructions.** SCC remains closed. Obtain separate explicit approval for authentication/deployment, the pilot and the principal array. Report identities, purpose, prerequisites, storage, occupancy, upper bound and charge assumptions from [WB1.7b](feasibility/wb1.7b.md) again before each submission. Recheck actual allocation, expiration, available slots, SU rate and queue state. Do not submit if the budget, scientific prerequisites or authorizations are missing. No automatic retries.

Use Bash from a verified review snapshot with the locked local environment. For a fresh extraction create the local environment with `uv sync --locked`. The archive contains the two candidate.json files. If regenerating from source only, with absent candidate directories, run

```bash
set -euo pipefail
umask 077
base=outputs/wb17b/final
for mode in pilot principal; do
    .venv/bin/python scc/transport17.py prepare "$mode" "$base/$mode"
done
```

### Build and private transfer after approval

Use the reviewed snapshot including the current physical scripts. No registry. Never overwrite the WB1.5a deployment. The following assumes a newly researcher-established SSH master and the original SCC project paths. ProxyCommand=false prevents fallback authentication if the master disappears. Do not automatically reconnect.

```bash
set -euo pipefail
umask 077
base=outputs/wb17b/final
remote=cshaigec@scc1.bu.edu
dest=/projectnb/trialscc/cshaigec/wb17b-review01
opts=(-o BatchMode=yes -o ControlMaster=no -o "ControlPath=$HOME/.ssh/control/%C" -o ProxyCommand=false)
mkdir "$base/deploy"
{ cat Dockerfile; printf '\nCOPY experiments/volumetric ./experiments/volumetric\n'; } |
  docker build --platform linux/amd64 -t ek505:wb17b-review01 -f - .
docker image inspect ek505:wb17b-review01 --format '{{.Architecture}} {{.Id}}' | tee "$base/deploy/docker-id.txt"
grep -q '^amd64 ' "$base/deploy/docker-id.txt"
make smoke-container PLATFORM=linux/amd64 IMAGE=ek505:wb17b-review01
docker run --rm --network none --platform linux/amd64 -e PYTHONPATH=/app/experiments/volumetric ek505:wb17b-review01 python -c 'import transport17, mujoco, numpy, platform; print(platform.machine(),mujoco.__version__,numpy.__version__)'
docker save -o "$base/deploy/image.tar" ek505:wb17b-review01
(cd "$base/deploy" && shasum -a 256 image.tar > archive.sha256)
ssh "${opts[@]}" "$remote" "umask 077 && mkdir '$dest' && mkdir '$dest/scc'"
scp "${opts[@]}" "$base/deploy/"{image.tar,archive.sha256} "$remote:$dest/"
scp "${opts[@]}" scc/{submit17.sh,submit.sh,job.sh} "$remote:$dest/scc/"
shasum -a 256 scc/{submit17.sh,submit.sh,job.sh} > "$base/deploy/scripts.sha256"
scp "${opts[@]}" "$base/deploy/scripts.sha256" "$remote:$dest/"
```

Use the previously qualified scc-i01 conversion route only if still permitted and host trust is established. Record the conversion transcript. Conversion is a separate authorized deployment activity and excluded from the array budget.

```bash
ssh "${opts[@]}" "$remote" "ssh -o BatchMode=yes -o StrictHostKeyChecking=yes scc-i01 bash -s -- '$dest'" <<'REMOTE'
set -euo pipefail
umask 077
cd "$1"
sha256sum -c archive.sha256
sha256sum -c scripts.sha256
test ! -e image.sif
export SINGULARITY_TMPDIR=$(mktemp -d /scratch/cshaigec.XXXXXX)
export SINGULARITY_CACHEDIR="$SINGULARITY_TMPDIR/cache"
singularity --version
singularity build --disable-cache image.sif docker-archive://image.tar
sha256sum image.sif > image.sha256
sha256sum -c image.sha256
REMOTE
scp "${opts[@]}" "$remote:$dest/image.sha256" "$base/deploy/"
image=$(cut -d' ' -f1 "$base/deploy/image.sha256")
printf 'Review new SIF digest %s\n' "$image"
```

### Bind and stage one approved bank

Run for the pilot first. For a later independently authorized full run use `mode=principal` with the same reviewed image, after accepting pilot behavior and recalculating the budget. Do not loop over both submissions.

```bash
mode=pilot
root="$base/$mode"
.venv/bin/python scc/transport17.py bind "$mode" "$root" --image "$image"
pin=$(shasum -a 256 "$root/input/bank.json" | cut -d' ' -f1)
printf 'Report bound digest %s and obtain approval before submission\n' "$pin"
ssh "${opts[@]}" "$remote" "cd '$dest' && umask 077 && mkdir '$mode' && mkdir '$mode/output'"
scp "${opts[@]}" -r "$root/input" "$remote:$dest/$mode/"
ssh "${opts[@]}" "$remote" "cd '$dest' && sha256sum -c scripts.sha256 && sha256sum -c image.sha256 && cd '$mode/input' && sha256sum -c inputs.sha256"
```

### Submission, monitoring and retrieval

Use only the applicable line after approval. The wrapper checks bank pin, schedule, cap and requested total in **core-seconds**. It creates a one-shot reservation before passing work to the existing submit.sh. A failed submission or incomplete result requires review. Do not clear the reservation and retry automatically.

Pilot only, 1,200 core-seconds ceiling

```bash
test "$mode" = pilot
ssh "${opts[@]}" "$remote" "cd '$dest' && bash scc/submit17.sh pilot 1200 '$pin'"
```

Principal only, 135,000 core-seconds ceiling, after re-binding and staging principal

```bash
test "$mode" = principal
ssh "${opts[@]}" "$remote" "cd '$dest' && bash scc/submit17.sh principal 135000 '$pin'"
```

Record the scheduler ID and use it for monitoring. Check all task exit statuses and actual occupation before proceeding.

```bash
read -r -p 'Grid Engine numeric job ID: ' job
[[ $job =~ ^[0-9]+$ ]]
ssh "${opts[@]}" "$remote" "qstat -u cshaigec"
ssh "${opts[@]}" "$remote" "qacct -j $job" | tee "$root/qacct.txt"
scp "${opts[@]}" -r "$remote:$dest/$mode/output" "$root/"
.venv/bin/python scc/transport17.py merge "$mode" "$root" --image "$image"
```

Merge is local. It requires every expected part exactly once and verifies the checksums, IDs, schedule, coverage and compatible measurements. The first pass preserves the raw aggregate. After route approval, provide a separate JSON file containing precisely the five numeric seconds fields reset, diversion, failed_return, drop_return and cleanup. No defaults. Finalize only principal data.

```bash
test "$mode" = principal
.venv/bin/python scc/transport17.py merge principal "$root" --image "$image" --routes approved-routes.json
shasum -a 256 "$root/transport.json"
```

Independently review and pin the printed transport digest. Keep scenario and time provenance with the output. To extend the bank, candidate("principal", larger_count) generates the identical trial prefix under the same version. Extension needs a new approved execution plan for the added IDs only, fresh bounds and validation of the combined bank. Never append duplicate results or reuse old output directories across identities.

## WB1.8a.2 superseding procedure for future approval only

See [repair evidence and gates](feasibility/wb1.8a.2.md). Do not reuse the old pilot, monolithic submission or old SIF. For this revision substitute base=outputs/wb18a2 and a fresh wb18a2-review01 tag and private destination for wb17b-review01 throughout the build and transfer section above. Rebuild after any protocol change. Prepare locally into absent directories only.

```bash
base=outputs/wb18a2
for mode in repair first10 next10; do
    .venv/bin/python scc/transport17.py prepare "$mode" "$base/$mode"
done
```

After separate authorization, use the preceding AMD64 smoke, private conversion, checksum, bind and input transfer steps for mode=repair alone. Replace the submission line with the following command only after approval of its bound digest.

```bash
ssh "${opts[@]}" "$remote" "cd '$dest' && bash scc/submit17.sh repair 180 '$pin'"
```

Retrieve and merge locally as above without routes. Only after independent approval of each stage repeat binding, verification and retrieval with mode=first10 and later mode=next10, replacing the wrapper arguments with first10 72000 or next10 72000 and that stage's pin. Require successful strict first10 merge and review before extension. Retain both raw directories. After both merges and route approval use

```bash
.venv/bin/python scc/transport17.py combine principal "$base" --image "$image" --routes approved-routes.json
```
