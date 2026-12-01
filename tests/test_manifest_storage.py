from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from rescuekit.common import RescueKitError, parse_sha256, safe_child, version_key
from rescuekit.manager import resolve_github_release_asset, resolve_versioned_component
from rescuekit.manifest import load_manifest, validate_manifest
from rescuekit.storage import build_plan, component_ids, component_space_bytes


class ManifestStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_manifest_is_valid_and_contains_required_profiles(self) -> None:
        validate_manifest(self.manifest)
        self.assertEqual(
            {"essential", "standard", "developer", "8gb", "16gb", "64gb", "custom"},
            set(self.manifest["profiles"]),
        )
        schema_path = Path(__file__).resolve().parent.parent / "manifest.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual("./manifest.schema.json", self.manifest["$schema"])
        self.assertIn("component", schema["$defs"])

    def test_standard_profile_preserves_eight_gigabyte_reserve(self) -> None:
        capacity = 62_430_000_000
        plan = build_plan(
            self.manifest,
            "standard",
            available_bytes=capacity,
            capacity_bytes=capacity,
        )
        self.assertTrue(plan.fits)
        self.assertGreaterEqual(plan.projected_free_bytes, 8_000_000_000)
        self.assertEqual((), plan.manual_components)

    def test_developer_profile_fits_with_reserve(self) -> None:
        capacity = 62_430_000_000
        plan = build_plan(
            self.manifest,
            "developer",
            available_bytes=capacity,
            capacity_bytes=capacity,
        )
        self.assertTrue(plan.fits)
        self.assertGreaterEqual(plan.projected_free_bytes, 8_000_000_000)

    def test_capacity_profiles_fit_their_nominal_drive_targets(self) -> None:
        expected = {
            "8gb": (8_000_000_000, 256_000_000),
            "16gb": (16_000_000_000, 512_000_000),
            "64gb": (64_000_000_000, 8_000_000_000),
        }
        for profile, (capacity, reserve) in expected.items():
            with self.subTest(profile=profile):
                plan = build_plan(
                    self.manifest,
                    profile,
                    available_bytes=capacity,
                    capacity_bytes=capacity,
                )
                self.assertEqual(reserve, plan.reserve_bytes)
                self.assertTrue(plan.fits)
                self.assertGreaterEqual(plan.projected_free_bytes, reserve)

    def test_sixteen_gigabyte_profile_keeps_windows_media_manual(self) -> None:
        plan = build_plan(
            self.manifest,
            "16gb",
            available_bytes=16_000_000_000,
            capacity_bytes=16_000_000_000,
        )
        self.assertIn("windows-11-x64", plan.manual_components)
        self.assertEqual(512_000_000, plan.reserve_bytes)

    def test_profile_reserve_is_used_for_single_component_operations(self) -> None:
        from rescuekit.storage import profile_reserve_bytes

        self.assertEqual(256_000_000, profile_reserve_bytes(self.manifest, "8gb", "systemrescue"))
        self.assertEqual(8_000_000_000, profile_reserve_bytes(self.manifest, "64gb", "ubcd"))
        self.manifest["active_profile"] = "16gb"
        self.assertEqual(512_000_000, profile_reserve_bytes(self.manifest, None, "windows-11-x64"))
        with self.assertRaisesRegex(RescueKitError, "not part of"):
            profile_reserve_bytes(self.manifest, "8gb", "windows-11-x64")

    def test_custom_profile_requires_explicit_component_ids(self) -> None:
        with self.assertRaises(RescueKitError):
            component_ids(self.manifest, "custom")
        self.assertEqual(
            ["systemrescue"],
            component_ids(self.manifest, "custom", ["systemrescue"]),
        )
        with self.assertRaisesRegex(RescueKitError, "Excluded components"):
            component_ids(self.manifest, "custom", ["hirens-bootcd-pe"])

    def test_archive_budget_includes_download_and_extracted_payload(self) -> None:
        component = next(
            item for item in self.manifest["components"] if item["id"] == "testdisk-win64"
        )
        self.assertEqual(
            component["expected_size_bytes"] + component["download_size_budget_bytes"],
            component_space_bytes(component),
        )

    def test_checksum_parser_supports_common_formats(self) -> None:
        checksum = "a" * 64
        self.assertEqual(checksum, parse_sha256(f"{checksum} *image.iso\n", "image.iso"))
        self.assertEqual(checksum, parse_sha256(f"SHA256 (image.iso) = {checksum}\n", "image.iso"))
        self.assertEqual(checksum, parse_sha256(f"{checksum}\n"))

    def test_checksum_parser_fails_if_requested_asset_is_missing(self) -> None:
        with self.assertRaises(RescueKitError):
            parse_sha256(f"{'a' * 64} *other.iso\n", "image.iso")

    def test_safe_child_rejects_path_traversal(self) -> None:
        with self.assertRaises(RescueKitError):
            safe_child(Path("/tmp/rescuekit"), "../outside")

    def test_safe_child_rejects_symlink_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            outside = Path(directory) / "outside"
            root.mkdir()
            outside.mkdir()
            try:
                (root / "linked").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("Symlink creation is not permitted on this Windows configuration.")
            with self.assertRaises(RescueKitError):
                safe_child(root, "linked/file")

    def test_release_versions_compare_numerically(self) -> None:
        self.assertGreater(version_key("13.10"), version_key("13.3"))
        self.assertGreater(version_key("26H2"), version_key("25H2"))

    def test_nixos_release_pattern_skips_nix_package_manager_version(self) -> None:
        component = next(
            item for item in self.manifest["components"] if item["id"] == "nixos-graphical"
        )
        pattern = re.compile(component["release_check"]["pattern"], re.IGNORECASE | re.MULTILINE)
        text = "Nix: the package manager\nCurrent version\n2.35.6\nNixOS\n: the Linux distribution\nCurrent version\n26.05"
        self.assertEqual("26.05", pattern.search(text).group(1))

    def test_github_release_resolver_pins_url_hash_and_actual_size(self) -> None:
        component = next(
            item for item in self.manifest["components"] if item["id"] == "rescuezilla"
        )
        digest = "a" * 64
        release = {
            "assets": [
                {
                    "name": "rescuezilla-2.7.0-64bit.resolute.iso",
                    "browser_download_url": "https://github.com/rescuezilla/rescuezilla/releases/download/2.7.0/rescuezilla-2.7.0-64bit.resolute.iso",
                    "digest": f"sha256:{digest}",
                    "size": 1800000000,
                }
            ]
        }
        resolve_github_release_asset(component, release, "2.7.0")
        self.assertEqual("2.7.0", component["latest_available_version"])
        self.assertEqual(digest, component["download_source"]["sha256"])
        self.assertEqual(1800000000, component["expected_size_bytes"])
        self.assertTrue(component["download_source"]["url"].startswith("https://"))

    def test_github_release_resolver_fails_closed_without_digest(self) -> None:
        component = next(
            item for item in self.manifest["components"] if item["id"] == "rescuezilla"
        )
        release = {
            "assets": [
                {
                    "name": "rescuezilla-2.7.0-64bit.resolute.iso",
                    "browser_download_url": "https://github.com/rescuezilla/rescuezilla/releases/download/2.7.0/rescuezilla-2.7.0-64bit.resolute.iso",
                    "size": 1800000000,
                }
            ]
        }
        with self.assertRaises(RescueKitError):
            resolve_github_release_asset(component, release, "2.7.0")

    def test_versioned_resolver_updates_source_and_signature_urls(self) -> None:
        component = next(
            item for item in self.manifest["components"] if item["id"] == "systemrescue"
        )
        resolve_versioned_component(component, "13.04")
        self.assertEqual("13.04", component["latest_available_version"])
        self.assertEqual(
            "https://fastly-cdn.system-rescue.org/releases/13.04/systemrescue-13.04-amd64.iso",
            component["download_source"]["url"],
        )
        self.assertEqual(
            "https://www.system-rescue.org/releases/13.04/systemrescue-13.04-amd64.iso.asc",
            component["download_source"]["signature"]["url"],
        )
        self.assertNotIn("sha256", component["download_source"])
        self.assertEqual(2_000_000_000, component["expected_size_bytes"])
        validate_manifest(self.manifest)


if __name__ == "__main__":
    unittest.main()
