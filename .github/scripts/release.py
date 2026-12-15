"""Transfer verified development-run images into a stable multi-platform release."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tarfile
import tomllib
from pathlib import Path

PLATFORMS = ("linux/amd64", "linux/arm64")
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
LABEL = "org.opencontainers.image."


def version_key(value: str) -> tuple[int, int, int]:
    match = VERSION.fullmatch(value)
    if match is None:
        raise ValueError(f"Expected a stable semantic version, got {value!r}")
    major, minor, patch = match.groups()
    return int(major), int(minor), int(patch)


def release_ref(ref: str, version: str) -> None:
    version_key(version)
    if ref != f"refs/tags/v{version}":
        raise ValueError(
            "Release tag must be vMAJOR.MINOR.PATCH and match pyproject.toml"
        )


def run(*args: str) -> str:
    return subprocess.check_output(args, text=True).strip()


def source_metadata(*, releasing: bool) -> dict[str, str]:
    version = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
    version_key(version)
    revision = run("git", "rev-parse", "HEAD")
    if releasing:
        if os.environ["GITHUB_EVENT_NAME"] != "push":
            raise ValueError("Publication requires a Git tag push")
        release_ref(os.environ["GITHUB_REF"], version)
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", revision, "origin/main"], check=True
        )
    repository = os.environ["GITHUB_REPOSITORY"]
    return {
        "source": f"https://github.com/{repository}",
        "revision": revision,
        "version": version,
        "image": f"ghcr.io/{repository.lower()}",
    }


def output(values: dict[str, str]) -> None:
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
        for key, value in values.items():
            print(f"{key}={value}", file=stream)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_image(image: str, platform: str, metadata: dict[str, str]) -> None:
    doc = json.loads(run("docker", "image", "inspect", "--format", "{{json .}}", image))
    if f"{doc['Os']}/{doc['Architecture']}" != platform:
        raise ValueError(f"Image platform mismatch for {image}")
    config = doc["Config"]
    if config["User"] != "65532:65532" or any(
        config["Labels"].get(LABEL + key) != metadata[key]
        for key in ("source", "revision", "version")
    ):
        raise ValueError(f"Image user or OCI metadata mismatch for {image}")


def archive_config(path: Path) -> str:
    with tarfile.open(path, "r:gz") as tar:
        manifest = tar.extractfile("manifest.json")
        if manifest is None:
            raise ValueError("Missing Docker archive manifest")
        (entry,) = json.load(manifest)
        config = tar.extractfile(entry["Config"])
        if config is None:
            raise ValueError("Missing Docker archive image config")
        return "sha256:" + hashlib.file_digest(config, "sha256").hexdigest()


def archive(image: str, platform: str, destination: Path) -> None:
    metadata = source_metadata(releasing=True)
    inspect_image(image, platform, metadata)
    destination.mkdir(parents=True, exist_ok=False)
    path = destination / "image.tar.gz"
    with (
        path.open("xb") as stream,
        subprocess.Popen(
            ["docker", "image", "save", "--platform", platform, image],
            stdout=subprocess.PIPE,
        ) as save,
    ):
        subprocess.run(["gzip", "-1"], stdin=save.stdout, stdout=stream, check=True)
        if save.wait():
            raise ValueError(f"Could not save {image}")
    (destination / "verified.json").write_text(
        json.dumps(
            dict(
                metadata,
                platform=platform,
                config_digest=archive_config(path),
                archive_sha256=sha256(path),
            )
        )
        + "\n"
    )


def checked_digest(value: str) -> str:
    if not DIGEST.fullmatch(value):
        raise ValueError(f"Invalid digest: {value!r}")
    return value


def descriptors(index: dict) -> dict[str, str]:
    pairs = [
        (
            f"{row['platform']['os']}/{row['platform']['architecture']}",
            checked_digest(row["digest"]),
        )
        for row in index["manifests"]
    ]
    result = dict(pairs)
    if len(pairs) != len(PLATFORMS) or set(result) != set(PLATFORMS):
        raise ValueError("Expected exactly one verified Linux AMD64 and ARM64 manifest")
    return result


def remote_document(reference: str, template: str = "--raw") -> dict:
    args = ("--raw",) if template == "--raw" else ("--format", template)
    return json.loads(
        run("docker", "buildx", "imagetools", "inspect", *args, reference)
    )


def remote_digest(reference: str, *, optional: bool = False) -> str | None:
    result = subprocess.run(
        [
            "docker",
            "buildx",
            "imagetools",
            "inspect",
            "--format",
            "{{json .Manifest}}",
            reference,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        error = result.stderr.strip()
        if optional and (
            f"{reference}: not found" in error or "manifest unknown" in error.lower()
        ):
            return None
        raise ValueError(f"Cannot inspect {reference}: {error}")
    return checked_digest(json.loads(result.stdout)["digest"])


def create_index(reference: str, *sources: str) -> None:
    subprocess.run(
        ["docker", "buildx", "imagetools", "create", "--tag", reference, *sources],
        check=True,
    )


def stage(root: Path) -> None:
    meta = source_metadata(releasing=True)
    image = meta["image"]
    tag = f"staging-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    verified_builds = {}
    for platform in PLATFORMS:
        architecture = platform.removeprefix("linux/")
        path = root / f"verified-image-{architecture}"
        record = json.loads((path / "verified.json").read_text())
        tar = path / "image.tar.gz"
        if (
            any(record[key] != value for key, value in meta.items())
            or record["platform"] != platform
        ):
            raise ValueError(
                f"Archive metadata does not match this release: {platform}"
            )
        if sha256(tar) != record["archive_sha256"]:
            raise ValueError(f"Image archive checksum mismatch: {platform}")
        config = archive_config(tar)
        if config != record["config_digest"]:
            raise ValueError(f"Image archive config digest mismatch: {platform}")
        subprocess.run(["docker", "load", "--input", str(tar)], check=True)
        local = f"adept-research:verified-{architecture}"
        inspect_image(local, platform, meta)
        verified_builds[platform] = (local, config)
    verified = {}
    for platform, (local, config) in verified_builds.items():
        architecture = platform.removeprefix("linux/")
        target = f"{image}:{tag}-{architecture}"
        subprocess.run(["docker", "tag", local, target], check=True)
        subprocess.run(["docker", "push", "--platform", platform, target], check=True)
        digest = remote_digest(target)
        assert digest is not None
        if remote_document(f"{image}@{digest}")["config"]["digest"] != config:
            raise ValueError(f"Registry config differs from verified image: {platform}")
        verified[platform] = digest

    target = f"{image}:{tag}"
    create_index(target, *(f"{image}@{digest}" for digest in verified.values()))
    digest = remote_digest(target)
    assert digest is not None
    if descriptors(remote_document(f"{image}@{digest}")) != verified:
        raise ValueError(
            "Registry index does not point to the verified platform images"
        )
    output({"image": image, "digest": digest})


def alias_should_move(old: str, new: str) -> bool:
    return version_key(old) < version_key(new)


def promote(digest: str) -> None:
    meta = source_metadata(releasing=True)
    image, version = meta["image"], meta["version"]
    stable = f"{image}@{checked_digest(digest)}"
    image_descriptors = descriptors(remote_document(stable))
    for child in image_descriptors.values():
        doc = remote_document(f"{image}@{child}", "{{json .Image}}")
        labels = doc["config"]["Labels"]
        if any(
            labels.get(LABEL + key) != meta[key]
            for key in ("source", "revision", "version")
        ):
            raise ValueError("Registry index source metadata mismatch")
    major, minor, _ = version_key(version)
    immutable = (version, f"sha-{meta['revision']}")
    planned = []
    for tag in (*immutable, str(major), f"{major}.{minor}", "latest"):
        target = f"{image}:{tag}"
        existing = remote_digest(target, optional=True)
        if existing == digest:
            continue
        if existing is not None:
            if tag in immutable:
                raise ValueError(
                    f"Immutable tag already names different content: {target}"
                )
            child = descriptors(remote_document(f"{image}@{existing}"))["linux/amd64"]
            previous = remote_document(f"{image}@{child}", "{{json .Image}}")["config"][
                "Labels"
            ][LABEL + "version"]
            if previous == version:
                raise ValueError(
                    f"Moving alias already names different content for {version}"
                )
            if not alias_should_move(previous, version):
                continue
        planned.append(target)
    for target in planned:
        create_index(target, stable)
        if remote_digest(target) != digest:
            raise ValueError(f"Promoted tag differs from the attested digest: {target}")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("metadata")
    save = sub.add_parser("archive")
    save.add_argument("image")
    save.add_argument("platform", choices=PLATFORMS)
    save.add_argument("destination", type=Path)
    sub.add_parser("stage").add_argument("root", type=Path)
    sub.add_parser("promote").add_argument("digest")
    args = cli.parse_args()
    match args.command:
        case "metadata":
            output(
                source_metadata(
                    releasing=os.environ["GITHUB_EVENT_NAME"] == "push"
                    and os.environ["GITHUB_REF"].startswith("refs/tags/")
                )
            )
        case "archive":
            archive(args.image, args.platform, args.destination)
        case "stage":
            stage(args.root)
        case "promote":
            promote(args.digest)


if __name__ == "__main__":
    main()
