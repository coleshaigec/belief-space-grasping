"""Exercise release guards without credentials or registry writes."""

import hashlib
import io
import json
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import release


def checksum(digit):
    return "sha256:" + digit * 64


def index_manifest(amd="a", arm="b"):
    return {
        "manifests": [
            {
                "platform": {"os": "linux", "architecture": arch},
                "digest": checksum(value),
            }
            for arch, value in (("amd64", amd), ("arm64", arm))
        ]
    }


class ReleasePolicyTests(unittest.TestCase):
    def test_release_ref(self):
        release.release_ref("refs/tags/v0.1.0", "0.1.0")
        for ref, version in (
            ("refs/heads/main", "0.1.0"),
            ("refs/tags/v0.1.1", "0.1.0"),
            ("refs/tags/v0.1.0-rc.1", "0.1.0-rc.1"),
            ("refs/tags/v00.1.0", "00.1.0"),
        ):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                release.release_ref(ref, version)

    def test_index_requires_both_architectures(self):
        doc = index_manifest()
        self.assertEqual(
            release.descriptors(doc),
            {"linux/amd64": checksum("a"), "linux/arm64": checksum("b")},
        )
        for invalid in (doc["manifests"][:1], [doc["manifests"][0]] * 2):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                release.descriptors({"manifests": invalid})

    def test_version_order_is_numeric(self):
        self.assertTrue(release.alias_should_move("0.9.9", "0.10.0"))
        self.assertFalse(release.alias_should_move("0.10.0", "0.9.9"))
        self.assertFalse(release.alias_should_move("0.10.0", "0.10.0"))

    def test_archive_uses_config_bytes_for_identity(self):
        config = b'{"architecture":"arm64","os":"linux"}'
        manifest = json.dumps([{"Config": "image.json"}]).encode()
        with TemporaryDirectory() as temp:
            path = Path(temp) / "image.tar.gz"
            with tarfile.open(path, "w:gz") as tar:
                for name, payload in (
                    ("manifest.json", manifest),
                    ("image.json", config),
                ):
                    entry = tarfile.TarInfo(name)
                    entry.size = len(payload)
                    tar.addfile(entry, io.BytesIO(payload))
            self.assertEqual(
                release.archive_config(path),
                "sha256:" + hashlib.sha256(config).hexdigest(),
            )

    def test_promotion_preserves_newer_aliases_and_immutable_tags(self):
        image = "ghcr.io/example/adept"
        new = checksum("c")
        old = checksum("d")
        different = checksum("e")
        meta = {
            "image": image,
            "version": "0.1.0",
            "revision": "a" * 40,
            "source": "https://github.com/example/adept",
        }
        tags = {
            f"{image}:0.1.0": new,
            f"{image}:latest": old,
            f"{image}:0": old,
        }

        def remote_document(reference, template="--raw"):
            if template == "--raw":
                return (
                    index_manifest()
                    if reference.endswith(new)
                    else index_manifest("f", "9")
                )
            labels = {
                release.LABEL + key: meta[key]
                for key in ("version", "revision", "source")
            }
            if reference.endswith(checksum("f")):
                labels[release.LABEL + "version"] = "0.2.0"
            return {"config": {"Labels": labels}}

        def publish(reference, source):
            self.assertEqual(source, f"{image}@{new}")
            tags[reference] = new

        with (
            patch.object(release, "source_metadata", return_value=meta),
            patch.object(release, "remote_document", side_effect=remote_document),
            patch.object(
                release, "remote_digest", side_effect=lambda ref, **_: tags.get(ref)
            ),
            patch.object(release, "create_index", side_effect=publish) as create,
        ):
            release.promote(new)
            self.assertEqual(create.call_count, 2)
            self.assertEqual(tags[f"{image}:latest"], old)
            self.assertEqual(tags[f"{image}:0"], old)
            self.assertEqual(tags[f"{image}:0.1"], new)
            self.assertEqual(tags[f"{image}:sha-{'a' * 40}"], new)
            tags[f"{image}:0.1.0"] = different
            with self.assertRaisesRegex(ValueError, "Immutable tag"):
                release.promote(new)
            self.assertEqual(create.call_count, 2)


if __name__ == "__main__":
    unittest.main()
