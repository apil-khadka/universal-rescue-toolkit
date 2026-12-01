from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rescuekit.common import RescueKitError
from rescuekit.cli import main as cli_main
from rescuekit.manager import apply_profile, initialize, write_inventory
from rescuekit.manifest import load_manifest
from rescuekit.ventoy import (
    THEME_TEXT,
    VentoyConfigConflict,
    build_config,
    write_ventoy_files,
)


class VentoyInitializationTests(unittest.TestCase):
    def test_init_creates_partition_root_config_and_offline_docs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            toolkit_root, manifest = initialize(volume_root, "standard")
            self.assertTrue((toolkit_root / "manifest.json").is_file())
            self.assertTrue((toolkit_root / "Documentation/QUICK_REFERENCE.md").is_file())
            self.assertTrue((toolkit_root / "Documentation/TOOL_CATALOG.md").is_file())
            self.assertTrue((toolkit_root / "README.md").is_file())
            config_path = volume_root / "ventoy/ventoy.json"
            theme_path = volume_root / "ventoy/theme/UniversalRescue/theme.txt"
            self.assertTrue(config_path.is_file())
            self.assertTrue(theme_path.is_file())
            config = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertIn("theme", config)
            self.assertIn("menu_alias", config)
            controls = {next(iter(item.items())) for item in config["control"]}
            self.assertIn(("VTOY_SECURE_BOOT_POLICY", "1"), controls)
            self.assertIn(("VTOY_WIN11_BYPASS_CHECK", "0"), controls)
            self.assertNotIn(("VTOY_DEFAULT_SEARCH_ROOT", "/UniversalRescue"), controls)
            self.assertEqual("standard", manifest["active_profile"])
            self.assertFalse(manifest["toolkit"]["ventoy_detected_at_init"])
            _, second_manifest = initialize(volume_root, "standard")
            self.assertFalse(second_manifest["toolkit"]["ventoy_detected_at_init"])

    def test_repository_ventoy_template_matches_generator(self) -> None:
        project_root = Path(__file__).resolve().parent.parent
        generated = build_config(load_manifest(), project_root)
        template = json.loads((project_root / "ventoy/ventoy.json").read_text(encoding="utf-8"))
        self.assertEqual(generated, template)
        self.assertEqual(
            THEME_TEXT,
            (project_root / "ventoy/theme/UniversalRescue/theme.txt").read_text(encoding="utf-8"),
        )

    def test_init_preserves_existing_user_config_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            config_path = volume_root / "ventoy/ventoy.json"
            config_path.parent.mkdir()
            config_path.write_text('{"custom_plugin":true}\n', encoding="utf-8")
            with self.assertRaises(VentoyConfigConflict):
                initialize(volume_root, "standard")
            self.assertEqual('{"custom_plugin":true}\n', config_path.read_text(encoding="utf-8"))
            self.assertFalse((volume_root / "UniversalRescue").exists())

    def test_init_backs_up_changed_documentation_before_refreshing_it(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            toolkit_root = volume_root / "UniversalRescue"
            docs = toolkit_root / "Documentation"
            docs.mkdir(parents=True)
            quickref = docs / "QUICK_REFERENCE.md"
            original = "Operator-authored recovery note.\n"
            quickref.write_text(original, encoding="utf-8")
            initialize(volume_root, "standard")
            backups = list(docs.glob("QUICK_REFERENCE.md.rescuekit-backup-*"))
            self.assertEqual(1, len(backups))
            self.assertEqual(original, backups[0].read_text(encoding="utf-8"))
            self.assertNotEqual(original, quickref.read_text(encoding="utf-8"))

    def test_cli_init_conflict_does_not_create_toolkit_directories(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            config_path = volume_root / "ventoy/ventoy.json"
            config_path.parent.mkdir()
            config_path.write_text('{"custom_plugin":true}\n', encoding="utf-8")
            result = cli_main(["init", "--root", str(volume_root), "--profile", "standard"])
            self.assertEqual(2, result)
            self.assertFalse((volume_root / "UniversalRescue").exists())

    def test_explicit_config_replacement_preserves_timestamped_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            config_path = volume_root / "ventoy/ventoy.json"
            config_path.parent.mkdir()
            original = '{"custom_plugin":true}\n'
            config_path.write_text(original, encoding="utf-8")
            initialize(volume_root, "standard", replace_config=True)
            backups = list(config_path.parent.glob("ventoy.json.rescuekit-backup-*"))
            self.assertEqual(1, len(backups))
            self.assertEqual(original, backups[0].read_text(encoding="utf-8"))
            self.assertIn("VTOY_SECURE_BOOT_POLICY", config_path.read_text(encoding="utf-8"))

    def test_config_refresh_refuses_to_overwrite_post_init_user_edits(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            _, manifest = initialize(volume_root, "standard")
            config_path = volume_root / "ventoy/ventoy.json"
            config_path.write_text('{"my_custom_setting":true}\n', encoding="utf-8")
            with self.assertRaises(VentoyConfigConflict):
                write_ventoy_files(manifest, volume_root)
            self.assertEqual('{"my_custom_setting":true}\n', config_path.read_text(encoding="utf-8"))

    def test_risky_profile_fails_preflight_before_any_component_download(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            initialize(volume_root, "developer")
            disk_usage = type("DiskUsage", (), {"total": 100_000_000_000, "used": 1, "free": 99_000_000_000})()
            with (
                patch("rescuekit.manager.shutil.disk_usage", return_value=disk_usage),
                patch("rescuekit.manager.install_component") as installer,
            ):
                with self.assertRaisesRegex(RescueKitError, "require --allow-risky"):
                    apply_profile(volume_root, "developer")
            installer.assert_not_called()

    def test_aliases_are_generated_only_for_present_managed_images(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            manifest = load_manifest()
            component = next(item for item in manifest["components"] if item["id"] == "systemrescue")
            relative = "UniversalRescue/Linux_Recovery/systemrescue/13.03/systemrescue.iso"
            image = volume_root / relative
            image.parent.mkdir(parents=True)
            image.write_bytes(b"test")
            component["installed"] = {
                "version": "13.03",
                "path": relative,
                "sha256": "0" * 64,
            }
            component["current_installed_version"] = "13.03"
            config = build_config(manifest, volume_root)
            aliases = [item for item in config["menu_alias"] if "image" in item]
            self.assertEqual(1, len(aliases))
            self.assertEqual("/" + relative, aliases[0]["image"])

    def test_optional_persistence_requires_existing_files_under_toolkit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            image = volume_root / "UniversalRescue/Operating_Systems/Linux/live.iso"
            backend = volume_root / "UniversalRescue/persistence/live.dat"
            image.parent.mkdir(parents=True)
            backend.parent.mkdir(parents=True)
            image.write_bytes(b"iso")
            backend.write_bytes(b"backend")
            manifest = load_manifest()
            manifest["ventoy"] = {
                "persistence": [
                    {
                        "image": "/UniversalRescue/Operating_Systems/Linux/live.iso",
                        "backend": "/UniversalRescue/persistence/live.dat",
                    }
                ]
            }
            config = build_config(manifest, volume_root)
            self.assertIn("persistence", config)
            self.assertEqual(1, len(config["persistence"]))

    def test_persistence_backend_arrays_are_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            image = volume_root / "UniversalRescue/Operating_Systems/Linux/live.iso"
            backend_one = volume_root / "UniversalRescue/persistence/live-one.dat"
            backend_two = volume_root / "UniversalRescue/persistence/live-two.dat"
            image.parent.mkdir(parents=True)
            backend_one.parent.mkdir(parents=True)
            image.write_bytes(b"iso")
            backend_one.write_bytes(b"backend-one")
            backend_two.write_bytes(b"backend-two")
            manifest = load_manifest()
            manifest["ventoy"]["persistence"] = [
                {
                    "image": "/UniversalRescue/Operating_Systems/Linux/live.iso",
                    "backend": [
                        "/UniversalRescue/persistence/live-one.dat",
                        "/UniversalRescue/persistence/live-two.dat",
                    ],
                    "autosel": 1,
                }
            ]
            config = build_config(manifest, volume_root)
            self.assertEqual(2, len(config["persistence"][0]["backend"]))

    def test_ventoy_filter_plugins_are_mutually_exclusive(self) -> None:
        manifest = load_manifest()
        manifest["ventoy"]["image_list"] = ["/UniversalRescue/one.iso"]
        manifest["ventoy"]["image_blacklist"] = ["/UniversalRescue/two.iso"]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(RescueKitError):
                build_config(manifest, Path(directory))

    def test_search_root_is_an_explicit_existing_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            (volume_root / "UniversalRescue").mkdir()
            manifest = load_manifest()
            manifest["ventoy"]["search_root"] = "/UniversalRescue"
            config = build_config(manifest, volume_root)
            controls = {next(iter(item.items())) for item in config["control"]}
            self.assertIn(("VTOY_DEFAULT_SEARCH_ROOT", "/UniversalRescue"), controls)
            manifest["ventoy"]["search_root"] = "/missing"
            with self.assertRaisesRegex(RescueKitError, "does not exist"):
                build_config(manifest, volume_root)

    def test_boot_configuration_replacement_is_validated_and_emitted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            image = volume_root / "UniversalRescue/Linux_Recovery/example.iso"
            replacement = volume_root / "ventoy/replacements/example.cfg"
            image.parent.mkdir(parents=True)
            replacement.parent.mkdir(parents=True)
            image.write_bytes(b"iso")
            replacement.write_text("set timeout=0\n", encoding="utf-8")
            manifest = load_manifest()
            entry = {
                "iso": "/UniversalRescue/Linux_Recovery/example.iso",
                "org": "/boot/grub/grub.cfg",
                "new": "/ventoy/replacements/example.cfg",
            }
            manifest["ventoy"]["conf_replace"] = [entry]
            config = build_config(manifest, volume_root)
            self.assertEqual([entry], config["conf_replace"])

    def test_boot_configuration_replacement_rejects_large_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            image = volume_root / "UniversalRescue/Linux_Recovery/example.iso"
            replacement = volume_root / "ventoy/replacements/example.cfg"
            image.parent.mkdir(parents=True)
            replacement.parent.mkdir(parents=True)
            image.write_bytes(b"iso")
            replacement.write_bytes(b"x" * (2 * 1024 * 1024))
            manifest = load_manifest()
            manifest["ventoy"]["conf_replace"] = [
                {
                    "iso": "/UniversalRescue/Linux_Recovery/example.iso",
                    "org": "/boot/grub/grub.cfg",
                    "new": "/ventoy/replacements/example.cfg",
                }
            ]
            with self.assertRaisesRegex(RescueKitError, "2 MB limit"):
                build_config(manifest, volume_root)

    def test_inventory_detects_payload_modification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            volume_root = Path(directory)
            toolkit_root = volume_root / "UniversalRescue"
            toolkit_root.mkdir()
            image = toolkit_root / "Linux_Recovery/systemrescue/13.03/systemrescue.iso"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"original")
            manifest = load_manifest()
            component = next(item for item in manifest["components"] if item["id"] == "systemrescue")
            relative = image.relative_to(volume_root).as_posix()
            component["current_installed_version"] = "13.03"
            component["installed"] = {
                "version": "13.03",
                "path": relative,
                "sha256": "0" * 64,
                "payload_sha256": "1" * 64,
            }
            image.write_bytes(b"modified")
            result = write_inventory(volume_root, toolkit_root, manifest, write_file=False)
            status = next(item for item in result["components"] if item["id"] == "systemrescue")["status"]
            self.assertEqual("changed", status)


if __name__ == "__main__":
    unittest.main()
