from __future__ import annotations

import hashlib
import io
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path
from unittest.mock import patch

from rescuekit.common import RescueKitError
from rescuekit.download import install_component
from rescuekit.manager import verify_component, write_inventory
from rescuekit.manifest import load_manifest, save_manifest
from rescuekit.ventoy import write_ventoy_files


class FakeResponse(io.BytesIO):
    def __init__(self, payload: bytes, url: str) -> None:
        super().__init__(payload)
        self.status = 200
        self.headers = {"Content-Length": str(len(payload)), "ETag": '"test-release"'}
        self._url = url

    def geturl(self) -> str:
        return self._url

    def getcode(self) -> int:
        return self.status

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


class InstallFlowTests(unittest.TestCase):
    def test_verified_install_rebuilds_menu_inventory_and_removes_previous_version(self) -> None:
        payloads = {
            "13.03": b"official test rescue image version one",
            "13.04": b"official test rescue image version two",
        }
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            toolkit_root = volume_root / "UniversalRescue"
            toolkit_root.mkdir()
            manifest = load_manifest()
            component = next(item for item in manifest["components"] if item["id"] == "systemrescue")
            source = component["download_source"]
            source.pop("checksum_url", None)
            source.pop("signature", None)
            source["url"] = "https://official.example/systemrescue.iso"
            source["filename"] = "systemrescue.iso"
            source["artifact_type"] = "file"
            first_digest = hashlib.sha256(payloads["13.03"]).hexdigest()
            source["sha256"] = first_digest
            component["expected_size_bytes"] = len(payloads["13.03"])
            component["size_is_estimate"] = False
            manifest_path = toolkit_root / "manifest.json"
            save_manifest(manifest_path, manifest)

            disk_usage = namedtuple("DiskUsage", "total used free")(100_000_000_000, 1, 99_000_000_000)
            with (
                patch("rescuekit.download.shutil.disk_usage", return_value=disk_usage),
                patch(
                    "rescuekit.download.urllib.request.urlopen",
                    return_value=FakeResponse(payloads["13.03"], source["url"]),
                ),
            ):
                first_install = install_component(
                    volume_root,
                    toolkit_root,
                    manifest,
                    manifest_path,
                    "systemrescue",
                )

            first_path = volume_root / first_install["path"]
            self.assertEqual(payloads["13.03"], first_path.read_bytes())
            self.assertTrue(verify_component(volume_root, "systemrescue")["verified"])
            self.assertFalse((toolkit_root / ".staging/systemrescue-13.03").exists())

            component["latest_available_version"] = "13.04"
            source["url"] = "https://official.example/systemrescue-13.04.iso"
            source["filename"] = "systemrescue-13.04.iso"
            source["sha256"] = hashlib.sha256(payloads["13.04"]).hexdigest()
            component["expected_size_bytes"] = len(payloads["13.04"])
            save_manifest(manifest_path, manifest)

            with (
                patch("rescuekit.download.shutil.disk_usage", return_value=disk_usage),
                patch(
                    "rescuekit.download.urllib.request.urlopen",
                    return_value=FakeResponse(payloads["13.04"], source["url"]),
                ),
            ):
                second_install = install_component(
                    volume_root,
                    toolkit_root,
                    manifest,
                    manifest_path,
                    "systemrescue",
                )
            second_path = volume_root / second_install["path"]
            self.assertEqual(payloads["13.04"], second_path.read_bytes())
            self.assertFalse(first_path.exists())
            self.assertTrue(verify_component(volume_root, "systemrescue")["verified"])
            self.assertTrue((toolkit_root / "Checksums/systemrescue-13.04.json").is_file())

            write_ventoy_files(manifest, volume_root)
            inventory = write_inventory(volume_root, toolkit_root, manifest, write_file=False)
            status = next(item for item in inventory["components"] if item["id"] == "systemrescue")["status"]
            self.assertEqual("verified", status)

    def test_configured_signature_fails_closed_without_gpg(self) -> None:
        payload = b"payload requiring a detached signature"
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            toolkit_root = volume_root / "UniversalRescue"
            toolkit_root.mkdir()
            manifest = load_manifest()
            component = next(item for item in manifest["components"] if item["id"] == "systemrescue")
            source = component["download_source"]
            source.pop("checksum_url", None)
            source["url"] = "https://official.example/signed.iso"
            source["filename"] = "signed.iso"
            source["sha256"] = hashlib.sha256(payload).hexdigest()
            source["signature"] = {
                "url": "https://official.example/signed.iso.asc",
                "key_url": "https://official.example/key.asc",
                "fingerprint": "0" * 40,
                "target": "artifact",
            }
            component["expected_size_bytes"] = len(payload)
            component["size_is_estimate"] = False
            manifest_path = toolkit_root / "manifest.json"
            save_manifest(manifest_path, manifest)
            disk_usage = namedtuple("DiskUsage", "total used free")(100_000_000_000, 1, 99_000_000_000)
            with (
                patch("rescuekit.download.shutil.disk_usage", return_value=disk_usage),
                patch("rescuekit.download.shutil.which", return_value=None),
                patch(
                    "rescuekit.download.urllib.request.urlopen",
                    return_value=FakeResponse(payload, source["url"]),
                ),
            ):
                with self.assertRaisesRegex(RescueKitError, "GnuPG is unavailable"):
                    install_component(
                        volume_root,
                        toolkit_root,
                        manifest,
                        manifest_path,
                        "systemrescue",
                    )
            self.assertIsNone(component["installed"])
            self.assertFalse(
                (toolkit_root / "Linux_Recovery/systemrescue/13.03/signed.iso").exists()
            )


if __name__ == "__main__":
    unittest.main()
