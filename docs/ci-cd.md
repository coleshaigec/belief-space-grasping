# CI/CD engineering and WP3a verification

## Initial audit

The approved state was clean at `7a4c80f`. Both local tracking metadata and the read-only public GitHub API identified `coleshaigec/belief-space-grasping` as a public repository with primary branch `main`. The checkout had no GitHub Actions workflows. The public metadata exposed no license. Repository permissions, tag rulesets, Actions repository settings and GHCR package visibility require maintainer-side inspection. No remote settings were changed.

The package version was `0.1.0` under Python 3.12, with a wheel/sdist built by Hatchling and dependencies pinned by `uv.lock`. `make setup`, `make verify`, `make smoke`, `make smoke-container`, `make smoke-render`, and `make demo` already covered the build and scientific checks. The archive-backed gate remained `make check PYTEST_ARGS=`. WP2 recorded 151 clean-checkout passes, 159 archive-backed passes and a native demo that took 4.04 seconds including launch. The default tests use no original transport archive. `.dockerignore` excludes environments, credentials and generated research data. Docker uses a digest-pinned Python base and uv image, with Debian dependencies sourced from a dated snapshot.

The three Docker roles have distinct contracts. The minimal runtime supports the MuJoCo fixtures with OSMesa and FFmpeg. The research image carries the standalone AdEPT demo, configurable research commands and figure dependencies. The dev image carries the engineering toolchain. Release distribution has a clear consumer for the research image, so the other two remain build targets. WP1's Cartesian test failed in AMD64 emulation on both its original and updated source. Linux AMD64 runner verification is still required.

## Workflow architecture

`.github/workflows/ci.yml` runs the existing Make verification interfaces on native Linux x86-64 and AArch64. The runner labels are `ubuntu-24.04` and `ubuntu-24.04-arm`. Each job asserts the machine architecture, so a build accepted under emulation cannot stand in for a native quality gate. Neither job installs QEMU. GitHub lists both standard labels for public repositories. [GitHub-hosted runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

```mermaid
flowchart LR
    E["PR to main, main push, dispatch or v* tag push"] --> X["Verify native Linux AMD64"]
    E --> A["Verify native Linux ARM64"]
    X --> Y["Save exact tested image on release-tag pushes"]
    A --> B["Save exact tested image on release-tag pushes"]
    Y --> G["Protected stable-tag release job"]
    B --> G
    G --> I["Validate archives and stage two platform digests"]
    I --> S["Validate and attest combined index"]
    S --> T["Promote immutable tags and applicable aliases"]
```

Each matrix leg executes `make setup`, `make verify`, the stdlib release-policy tests, `make package-check`, `make smoke STEPS=5`, and `make demo` with a fresh destination. `make verify` retains lock consistency, Ruff lint and format checks, Pyright and the complete archive-free Pytest gate. The two Buildx steps then build and locally load the `runtime` and `research` targets. The job runs `make smoke-container`, `make smoke-render` and `make smoke-research` against those exact local images and requires a generated MP4. The package check makes the existing wheel/sdist check portable using an isolated virtualenv and the hashed export of runtime requirements. The test imports and starts the installed wheel outside the source tree. The GitHub jobs need no private archives, SCC access or developer credentials. CI does not launch the original research campaigns.

| Event | Native verification | Upload tested image archives | GHCR write |
| --- | --- | --- | --- |
| PR targeting `main`, including forks | Both legs | No | No |
| Push to `main` | Both legs | No | No |
| Manual workflow dispatch | Both legs | No | No |
| Push of stable `vMAJOR.MINOR.PATCH`, matching package version, on `main` ancestry | Both legs | Each successful leg | Only for a protected ref after both legs pass and the release environment allows the job |
| Other `v*` tag, version mismatch or tag outside `main` ancestry | Native source gates run, then release metadata validation fails | No | No |
| Stable matching tag without ref protection | Both legs | Each successful leg | No |
| Failure or cancellation of either required architecture | Available evidence from each leg | Successful legs may upload | No |

Branch and PR concurrency cancels superseded work. The matrix disables fail-fast so one architecture can finish and report while the other fails. Publication is serialized and a running publisher is never canceled by a newer publisher. GitHub's default concurrency holds one pending publication, so commission one release at a time. A canceled pending release can be re-run after the active publication finishes. [GitHub concurrency behavior](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).

## Container distribution and versioning

Only the standalone research image is destined for `ghcr.io/coleshaigec/belief-space-grasping`. Runtime and dev remain useful local targets. Extending the runtime would require research dependencies for numerical users. Publishing dev would ship tools and test sources with little end-user value. The research image runs as UID/GID 65532 by default. With no arguments, it runs the scientific demo into `/app/results/demo`. Every existing explicit subcommand is still available, including `--help` and `experiment`. Users can retrieve default results from the stopped container or bind a writable output directory when calling an explicit command. MuJoCo GL is disabled for the demo, and Matplotlib uses the CPU-only Agg backend. No source, display, GPU or privileged execution is needed.

The workflow publishes stable release tags only. Development-branch images have no moving public tag. A successful release promotes:

- `X.Y.Z` and `sha-<40-character Git commit SHA>` as write-once tags.
- `X.Y` as the greatest published stable patch in that minor line.
- `X` as the greatest published stable release in that major line.
- `latest` as the greatest published and attested stable release by semantic version.

A pre-existing immutable tag may be reused only when its digest is identical. Moving aliases use numeric version comparison. Equal versions with different digests fail rather than silently switching content. The workflow checks the Git tag against `pyproject.toml` and requires its checked-out commit to be an ancestor of `origin/main`. This design intentionally limits the release channel to stable three-number versions. GitHub package owners retain the ability to alter registry state outside the workflow. Pin the manifest digest for reproducible downstream execution.

Every research build receives the source URL, source revision and package version as OCI labels. The research execution manifest also records the built-in Git revision when the image has no checkout. Each native runner saves a compressed Docker archive of the locally tested platform after the scientific checks pass. It records the archive SHA-256 and the image config digest extracted from the archive. The publisher verifies both archives before any upload, loads them, and inspects their labels and platform. It pushes each single-platform payload under an attempt-specific staging tag, verifies the registry config digest and creates an OCI-compatible multi-platform index with Buildx. This can be an OCI image index or a Docker v2 manifest list depending on the source manifest media types accepted by the registry. Both platforms must match the verified descriptors. The config digest commits to the image root filesystem diff IDs. Registry transport can recompress layers while preserving that tested content. There is no release-time rebuild. [Docker archive format](https://docs.docker.com/reference/cli/docker/image/save/), [Buildx index construction](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/).

The final index digest is the subject of a GitHub provenance attestation. Stable and moving tags are applied to that same digest after attestation. A failure can leave staging references without a release promotion. Keep them distinct from release commands. Staging references may share a digest with released tags, so inspect package version relationships before any cleanup. [GitHub container provenance](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations).

## Security, caching and resources

The workflow has `contents: read` by default and checkout does not persist credentials. PR code runs on GitHub-hosted VMs under `pull_request`. Only the protected-tag publication job receives `packages: write`, `attestations: write`, and `id-token: write`. It authenticates using the job's `GITHUB_TOKEN` via standard input. The token is never passed to a container build. The `ghcr-release` environment must be configured with maintainer approval before commissioning. The job consumes only release archives from its own workflow run. The pinned download action checks GitHub's artifact digest and the promotion helper separately checks the archive and tested image digests. [GitHub Actions security settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository), [Package publication permissions](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry).

All externally sourced actions use full verified commit SHAs. Dependabot proposes weekly Actions updates as reviewable pull requests. The Python lock, the pinned OS and uv base digests, and the existing dated Debian package index remain authoritative. Scientific dependency updates remain explicit review work. Buildx uses separate GitHub layer cache scopes by target and architecture, with minimal cache exports. Native uv caching keys off `uv.lock`. Branch and PR runs do not retain large image archives. Release transfer archives expire after three days, and Buildx's automatically uploaded build records are disabled to avoid redundant artifacts.

This implementation adds signed build provenance. It leaves SBOM generation and vulnerability scanning for review after initial commissioning. A meaningful SBOM should inventory the exact published architecture payloads, including Debian and Python packages. A scanner should cover those same digests with a dated database and an explicit severity, fix availability and disposition policy. The pinned Debian snapshot makes such reporting useful, but findings can require a deliberate scientific-platform update. No scanner was run and there are no scan findings classified here. The workflow makes no vulnerability-free claim. No paid scanner or external credential is required.

Measured local verification durations below are for an Apple Silicon workstation and locally available caches. For planning, budget roughly 6–15 hosted minutes per platform for a cold verification job and 4–10 minutes with useful caches. The two matrix legs run in parallel but consume approximately 12–30 combined runner-minutes cold, excluding publication. A release adds roughly 4–12 runner-minutes for two archive transfers, loading, pushes and signing. These are estimates until the initial GitHub runs report observed times. Standard hosted runners are free for public repositories under GitHub's current policy. Image archive transfer space must remain within GitHub Actions artifact and cache quotas. [GitHub-hosted runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [Actions limits](https://docs.github.com/en/actions/reference/limits).

## WP3b commissioning procedure

The following steps belong to the researcher after WP3a review. No write operation in this procedure was executed in WP3a.

1. Review `.github/workflows/ci.yml`, `.github/dependabot.yml`, `.github/scripts/`, the Dockerfile defaults and labels, the two new Make targets, the revision fallback in `experiments/research_runs.py`, and this report. Inspect `git status --short --untracked-files=all` and `git diff --check`. Confirm that no private research evidence, local credentials or generated archives enter the commit.
2. In repository **Settings → Actions → General**, enable the pinned action providers in the workflow, retain read-only default workflow permissions, and keep fork PR write tokens and secrets disabled. On initial commissioning, approve a fork workflow only after reviewing its contents. Configure a tag ruleset for `v*` that protects release refs and restricts tag creation, updates and deletion to approved release maintainers. Configure the `ghcr-release` environment to permit those tags, require appropriate reviewer approval, and control who can bypass protection. Use a separate reviewer if preventing self-review. Confirm the `main` merge rules require both native verify checks once the first run establishes their names.
3. Commit and push a review branch manually. Create a PR targeting `main`. These are the proposed commands, with `wp3a-ci` as an example branch.

   ```sh
   git switch -c wp3a-ci
   git add .github Dockerfile Makefile experiments/research_runs.py docs/ci-cd.md
   git diff --cached --check
   git diff --cached --stat
   git commit -m "Add native CI and verified GHCR release workflow"
   git push -u origin wp3a-ci
   gh pr create --base main --head wp3a-ci
   ```

4. Inspect the **CI and container release** run. Expect `Verify Linux amd64` to report `Linux x86_64` and `Verify Linux arm64` to report `Linux aarch64`. Both must execute all 151 default tests, including `test_t5_t6_tracking_and_isolation`, and pass the distribution check, numeric fixture, rendering and mount-free research demo. Review the checks before merging. The push to `main` repeats verification and leaves publication skipped. From the CLI, use `gh run list --workflow ci.yml`, `gh run view RUN_ID`, and `gh run view RUN_ID --log-failed`. For failed native Cartesian tests, retain the machine label, wheel versions, test output and MuJoCo warning. Keep the gate failing until the researcher authorizes scientific remediation.
5. Once ready to publish an approved stable package version, update the version and lock through a separate reviewed change if a version change is needed. Check `main` has the accepted workflow and green gates. Then create and push one reviewed tag from that commit. The value below is read from package metadata.

   ```sh
   git switch main
   git pull --ff-only origin main
   VERSION=$(uv run --locked python -c 'import tomllib; from pathlib import Path; print(tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"])')
   git tag -a "v$VERSION" -m "Release $VERSION"
   git push origin "refs/tags/v$VERSION"
   ```

6. Review the matching tag run and both native verification results before approving the protected environment. Expect two `verified-image-*` artifacts with three-day retention and one `Publish verified release to GHCR` job. The job validates transfer hashes and image metadata, stages the two platform manifests, signs the combined digest, then promotes the release tags. If the publisher job is skipped on a valid tag, inspect `github.ref_protected`, native check results and the ruleset. For authentication failures, verify that the package allows the repository's Actions access and that the environment and repository settings permit the authorized token. Correct configuration and rerun only the failed release job when artifacts are still present. A partial publication may have left immutable tags or staging refs. Inspect their digests before any recovery. A rerun that rebuilds images and encounters an immutable digest mismatch stops for manual review.
7. In the GHCR package settings, link or confirm the linked repository and the associated Actions access if needed. Change package visibility to **Public** only after the researcher approves distribution. GitHub documents separate package visibility and anonymous pulls for public container packages. [GHCR visibility and Actions access](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility).

   Use a fresh client without GitHub credentials, or an isolated Docker config with empty registry auth and no credential helpers. With the package URL and approved version known, run:

   ```sh
   IMAGE=ghcr.io/coleshaigec/belief-space-grasping
   ANON_DOCKER=$(mktemp -d)
   printf '%s\n' '{"auths":{"ghcr.io":{}}}' >"$ANON_DOCKER/config.json"
   DOCKER_CONFIG="$ANON_DOCKER" docker buildx imagetools inspect "$IMAGE:$VERSION"
   DOCKER_CONFIG="$ANON_DOCKER" docker pull --platform linux/amd64 "$IMAGE:$VERSION"
   DOCKER_CONFIG="$ANON_DOCKER" docker pull --platform linux/arm64 "$IMAGE:$VERSION"
   DOCKER_CONFIG="$ANON_DOCKER" docker run --rm --pull never --network none "$IMAGE:$VERSION"
   gh attestation verify "oci://$IMAGE:$VERSION" --repo coleshaigec/belief-space-grasping
   ```

   Run the demo on a verified native platform, selecting `--platform` when needed to match that host. The two anonymous pulls prove public availability of each platform payload. They are separate from native execution evidence. Compare the reported index digest with the signed digest and inspect the `sha-` tag, stable tag, applicable aliases and `latest` policy. Retain the default demo log and verify persisted outputs using the command below. An authenticated pull alone does not meet commissioning acceptance.

8. A GitHub release page is an optional researcher-controlled action after these checks. Final acceptance requires completed native jobs, matching signed and promoted index digests, explicit public package visibility, anonymous access and a successful no-argument demo. Any GHCR access or runner failure leaves commissioning incomplete.

## WP4 handoff

Candidate badge image URL is `https://github.com/coleshaigec/belief-space-grasping/actions/workflows/ci.yml/badge.svg?branch=main&event=push`. Link it to `https://github.com/coleshaigec/belief-space-grasping/actions/workflows/ci.yml`. Add it after the first successful main workflow.

After public commissioning, a candidate quick start is `docker run --rm ghcr.io/coleshaigec/belief-space-grasping:latest`. To retain results using the same image interface, use:

```sh
mkdir -p "$PWD/adept-runs"
docker run --rm --network none --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD/adept-runs,target=/runs" \
  ghcr.io/coleshaigec/belief-space-grasping:latest demo --output /runs/demo-first
```

Both commands are proposed for public documentation after anonymous access has been demonstrated. Replace the alias with an immutable release tag or index digest when citing a reproducible run. Keep the approved manuscript archive and licensing material in the separate WP4 release plan.

## WP3a local verification and review inventory

Local verification ran on macOS ARM64 and the ARM64 Linux Docker Desktop VM with Docker 29.8.0 and Buildx 0.37.1. Native CPython was 3.12.14 and the containers used CPython 3.12.16. Local AMD64 image execution used Docker Desktop emulation. The clean source copy had no research outputs or virtualenv. Logs and temporary outputs are under `/tmp/ek505-wp3a`. The original WB1.8b transport file retained byte SHA-256 `a737ecfa6412c1f1017f22b6c69e0d3bb800ac17170f98b7b1d0d677c83eb224`.

| Platform | Verified locally | Requires commissioning |
| --- | --- | --- |
| Native macOS ARM64 | Clean provisioning, all native gates, isolated distribution check, numerical smoke, scientific demo, and the archive-backed suite | GitHub-hosted platforms are different environments. |
| Linux ARM64 on ARM64 Docker Desktop VM | Runtime and research construction and execution, numeric smoke, OSMesa MP4, default demo, content/metadata checks and complete dev gate | Native GitHub ARM64 check and release publication. |
| Linux AMD64 under emulation | Runtime and research construction, numerical and rendering fixtures, default scientific demo and content/metadata checks | The full emulated gate still fails the existing Cartesian test. It cannot qualify the architecture for publication. |
| Native Linux AMD64 | Not available in the local environment | Complete default suite and every runtime gate on the GitHub x86-64 runner. |
| Two-platform registry distribution | Local archive verification and a read-only Buildx check | Protected publication job, attestation, actual index digests, publicly visible package and anonymous pull. |

### Commands and observations

Native checks used uv 0.12.10 and the repository lock. The following durations include startup and local parallel load. Docker-reported image sizes describe the local engine's representation, separate from compressed archive transfer size.

| Local command | Exit | Observed |
| --- | --- | --- |
| `/tmp/ek505-wp3a/actionlint -color` | 0 | Workflow syntax and expressions passed with actionlint 1.7.12. The downloaded archive was verified against the upstream SHA-256. |
| `for script in .github/scripts/*.sh; do bash -n "$script"; done` | 0 | Both shell helpers parsed. |
| `uv run --locked python -m unittest discover -s .github/scripts -p 'test_*.py'` | 0 | Five release-policy tests passed. They use in-memory or temporary fixtures and make no registry writes. |
| `.venv/bin/pyright .github/scripts` | 0 | Zero errors, warnings or information messages. |
| `make setup && make verify && make package-check && make smoke STEPS=5 && make demo OUT=/tmp/ek505-wp3a/native-demo` | 0 | 151 tests passed, eight archive cases deselected, four existing MuJoCo warnings. Built both distributions and installed the wheel with hash-verified dependencies. Both installed entry points worked outside the checkout. Smoke and demo passed. Combined wall time 190.19 seconds. |
| `make check PYTEST_ARGS=` | 0 | 159 passed and four existing warnings. Combined wall time 62.20 seconds including lock, Ruff and Pyright. |
| `make build TARGET=runtime PLATFORM=linux/arm64 IMAGE=adept-runtime:ci` | 0 | Built in 21.37 seconds locally. Docker reported 1,135,459,966 bytes. |
| Labeled Buildx ARM64 research build described below | 0 | Built in 103.51 seconds. Docker reported 1,406,580,324 bytes. |
| `make smoke-container smoke-render experiment-smoke scenario-smoke characterization-smoke PLATFORM=linux/arm64 IMAGE=adept-runtime:ci STEPS=5 RESULTS=/tmp/ek505-wp3a/runtime-results`, then `make smoke-research PLATFORM=linux/arm64 IMAGE=adept-research:verified-arm64 RESULTS=/tmp/ek505-wp3a/arm64-results` | 0 | All runtime fixtures completed, followed by the mount-free non-root demo and content inspection. Combined wall time 177.38 seconds under concurrent load. |
| `make build TARGET=dev PLATFORM=linux/arm64 IMAGE=adept-dev:wp3-arm64`, then `docker run --rm --pull never --platform linux/arm64 --network none adept-dev:wp3-arm64 make check` | 0 | 151 passed, eight deselected and four warnings. |
| Labeled Buildx AMD64 research build, runtime build and emulated smoke commands described below | 0 | Both images built. Research image reported 1,677,025,931 bytes and runtime 1,188,755,975 bytes. Numeric smoke, OSMesa rendering and default AdEPT execution completed under emulation. Combined wall time 574.78 seconds including builds and checks. |
| `make build TARGET=dev PLATFORM=linux/amd64 IMAGE=adept-dev:wp3-amd64`, then `docker run --rm --pull never --platform linux/amd64 --network none adept-dev:wp3-amd64 make check` | 2 | Static gates passed. Pytest reported 150 passes, eight deselections and one existing Cartesian instability failure. The failure occurred at QPOS DOF 6 and simulated time 0.0300 s. |
| `git diff --check`, `git diff --cached --exit-code`, and `git ls-files -ci --exclude-standard` | 0 | No whitespace errors, staged changes or tracked files matching current ignore rules. |

The native warning is the existing MuJoCo flex message about missing equality constraints or passive forces. The AMD64 emulation failure is the separate existing Cartesian guard seen in WP1. No fixes or tolerance changes were made. Native Linux AMD64 remains unobserved.

The research image was built once per architecture from the clean source copy with local metadata matching the inspected source revision and current package version. The following were the local build commands, with `arch=arm64` and `arch=amd64`.

```sh
revision=$(git rev-parse HEAD)
docker buildx build --platform "linux/$arch" --target research --load --provenance=false \
  --build-arg IMAGE_SOURCE=https://github.com/coleshaigec/belief-space-grasping \
  --build-arg IMAGE_REVISION="$revision" --build-arg IMAGE_VERSION=0.1.0 \
  --tag "adept-research:verified-$arch" .

# Additional emulated AMD64 fixtures
make build PLATFORM=linux/amd64 TARGET=runtime IMAGE=adept-runtime:wp3-amd64
make smoke-research PLATFORM=linux/amd64 IMAGE=adept-research:verified-amd64 \
  RESULTS=/tmp/ek505-wp3a/amd64-results
make smoke-container smoke-render PLATFORM=linux/amd64 IMAGE=adept-runtime:wp3-amd64 \
  STEPS=5 RESULTS=/tmp/ek505-wp3a/runtime-amd64-results
```

The two demos reported 16 paired arrivals per policy. Immediate-grasp rate was 0.051094890510948905 normalized value/s and AdEPT rate was 0.14733969986357437. Scenario IDs, decisions, outcomes and realized rates matched between ARM64 and emulated AMD64. Both execution manifests recorded the embedded revision and correct Linux architecture. The smoke checked non-root execution, confirmed a no-mount container configuration, copied the completed report, and checked the image's expected filesystem and development-dependency absences.

The writable bind test used the command below. It exited 0, persisted output under the host user's UID, and produced four arrivals with the requested policy override on a read-only root filesystem. The same image also handled explicit `--help`.

```sh
docker run --rm --pull never --network none --cap-drop ALL --read-only --tmpfs /tmp:rw \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source=/private/tmp/ek505-wp3a/research-persist,target=/runs \
  adept-research:verified-arm64 demo --output /runs/bounded \
  --calibration-count 3 --evaluation-count 4 --calibration-seed 9 --evaluation-seed 10
```

The local release transfer test provided mock GitHub environment variables for a stable tag event. It created no Git refs. Both platform archives saved and loaded with exit 0. ARM64 took 55.98 seconds with a 340,736,614-byte archive and config digest `sha256:936b18bc719dd3c7ddacdfb31cef7311f1def9966c17c33d2e4380e73b5c0c0b`. AMD64 took 113.12 seconds with a 405,343,748-byte archive and config digest `sha256:fdabd57f095a97982ec7470be4082aebba8f95621aaddbb8b8f8158d0a01cece`. The loaded images retained their platforms, labels, revision and non-root user. Read-only Buildx inspection verified the `.Manifest` digest and single-image `.Image.config.Labels` JSON contracts against the pinned upstream uv image. A two-platform `docker buildx imagetools create --dry-run` using that public dependency's exact AMD64 and ARM64 digests produced the two expected descriptors. The Buildx inspection of a nonexistent tag returned the distinct missing-manifest condition. Both read-only checks exited 0. No substitute registry publication was performed.

```sh
export GITHUB_EVENT_NAME=push GITHUB_REF=refs/tags/v0.1.0
export GITHUB_REPOSITORY=coleshaigec/belief-space-grasping
# Run with arch=arm64 and arch=amd64.
.venv/bin/python .github/scripts/release.py archive "adept-research:verified-$arch" \
  "linux/$arch" "/tmp/ek505-wp3a/saved-$arch"
docker load --input "/tmp/ek505-wp3a/saved-$arch/image.tar.gz"
```

The final ARM64 rerun of `make smoke-research IMAGE=adept-research:verified-arm64 RESULTS=/tmp/ek505-wp3a/default-final` verified the embedded revision without a platform override. A read-only inspection with all capabilities dropped found neither a root uv cache nor Docker credential config. Containerized FFprobe read 26 H.264 frames at 640 × 360 and 25 fps from the ARM64 OSMesa smoke. This group of checks exited 0 in 89.72 seconds.

### New verification fixtures

| Check | Inputs, rationale and observed result |
| --- | --- |
| `test_release_ref` | Matching stable `refs/tags/v0.1.0` and package version pass. `main`, a mismatched stable version, prerelease suffix and leading-zero version are rejected. Only the declared release channel is valid. Passed. |
| `test_index_requires_both_architectures` | In-memory descriptors with fixed repeated-letter digests and explicit Linux AMD64/ARM64 platform fields. Both unique legs are required. A partial inventory and duplicated AMD64 are rejected. Passed. |
| `test_version_order_is_numeric` | Compare `0.9.9` and `0.10.0` in both directions, and equality. The version comparison transfers a moving alias only forward. Passed. |
| `test_archive_uses_config_bytes_for_identity` | Temporary gzip tar with a Docker `manifest.json` entry referencing `image.json`. The known ARM64 config payload bytes produce the expected SHA-256. This distinguishes the Docker archive hash, config digest and manifest-list digest. Passed. |
| `test_promotion_preserves_newer_aliases_and_immutable_tags` | Mock registry with a matching immutable version, newer major and latest aliases, missing minor and commit aliases, then a conflicting immutable version. Only the missing permitted aliases are written. The conflict fails before promotion. Passed. |
| `make smoke-research` | Starts the image default with no mounts, no network, dropped capabilities and UID/GID 65532. Copies the 16-arrival demo output from the stopped container. Confirms pairing, Bayesian updates, valid grasp forces, synthetic evidence labeling, source-revision provenance, and expected absence of private data and tooling. Passed on Linux ARM64 and under AMD64 emulation. |

### File inventory and boundaries

- `.github/workflows/ci.yml` contains the two native verification legs and the protected, same-run artifact release job.
- `.github/dependabot.yml` proposes maintenance updates for pinned Actions.
- `.github/scripts/check-package.sh` and `.github/scripts/check-research-image.sh` provide reusable local checks.
- `.github/scripts/release.py` validates release metadata, archive identity, platform descriptors and promotion order. `.github/scripts/test_release.py` tests the release guards without registry access.
- `Dockerfile` supplies research OCI labels, default demo and source revision. `experiments/research_runs.py` records that revision as a fallback outside a Git checkout.
- `Makefile` exposes package and research image checks. `docs/ci-cd.md` records design, verified evidence, limits and the researcher commissioning procedure.

The workflow's permission boundary is expressed directly in its release job.

```yaml
needs: verify
if: github.event_name == 'push' && github.ref_type == 'tag' && github.ref_protected && needs.verify.result == 'success'
environment: ghcr-release
permissions:
  contents: read
  packages: write
  id-token: write
  attestations: write
```

All ten changed paths are unstaged. Git remains at `7a4c80f`, with no change to source history. No production research campaign, remote verification job or SCC workload was started. SCC scheduler IDs are none and consumption is 0 SU. GitHub workflow execution, registry writes, tag visibility, signed provenance and anonymous access await WP3b.
