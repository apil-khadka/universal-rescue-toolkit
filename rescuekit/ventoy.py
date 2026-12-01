from __future__ import annotations

import json
import hashlib
import logging
from pathlib import Path
from typing import Any
from datetime import datetime, timezone

from .common import RescueKitError, atomic_write_bytes, atomic_write_json, safe_child
from .manifest import component_map

LOG = logging.getLogger("rescuekit")
CONFIG_MARKER = ".rescuekit-config.json"


class VentoyConfigConflict(RescueKitError):
    """Raised when the manager would overwrite unrecognized user Ventoy files."""


THEME_TEXT = r'''desktop-color: "#0b1220"
title-text: "UNIVERSAL RESCUE"
title-color: "#e2e8f0"

+ boot_menu {
  left = 18%
  top = 24%
  width = 64%
  height = 58%
  item_height = 34
  item_color = "#cbd5e1"
  selected_item_color = "#f8fafc"
  icon_width = 24
  icon_height = 24
  item_icon_space = 10
}

+ label {
  top = 89%
  left = 18%
  width = 64%
  height = 24
  text = "Verified recovery media  |  F7: text menu fallback"
  color = "#94a3b8"
}
'''

CATEGORY_ALIASES = [
    ("Operating_Systems/Windows", "Windows Install and Recovery"),
    ("Operating_Systems/Linux", "Linux Installers"),
    ("Windows_Recovery", "Windows Recovery"),
    ("Linux_Recovery", "Linux Recovery"),
    ("Backup_and_Recovery", "Backup and Data Recovery"),
    ("Partition_Tools", "Partition and Storage Tools"),
    ("Hardware_Diagnostics", "Hardware Diagnostics"),
    ("Network_and_Security", "Network and Security"),
    ("PortableApps", "Portable Applications"),
]


def _ventoy_image_path(relative_path: str) -> str:
    normalized = relative_path.replace("\\", "/")
    if not normalized.startswith("UniversalRescue/"):
        raise RescueKitError(f"Ventoy alias path is outside UniversalRescue: {relative_path}")
    return "/" + normalized


def build_config(manifest: dict[str, Any], volume_root: Path) -> dict[str, Any]:
    settings = manifest.get("ventoy", {})
    entries: list[dict[str, str]] = [
        {"dir": f"/UniversalRescue/{path}", "alias": alias}
        for path, alias in CATEGORY_ALIASES
    ]
    for component in manifest["components"]:
        installed = component.get("installed") or {}
        relpath = installed.get("path")
        if not relpath:
            continue
        path = safe_child(volume_root, relpath)
        if not path.is_file() or path.suffix.casefold() not in {".iso", ".img", ".wim", ".vhd", ".vhdx", ".efi"}:
            continue
        entries.append(
            {
                "image": _ventoy_image_path(relpath),
                "alias": f"{component['name']} — {installed.get('version', component['latest_available_version'])}",
            }
        )

    config: dict[str, Any] = {
        "control": [
            {"VTOY_DEFAULT_MENU_MODE": "1"},
            {"VTOY_FILT_DOT_UNDERSCORE_FILE": "1"},
            {"VTOY_WIN11_BYPASS_CHECK": "0"},
            {"VTOY_WIN11_BYPASS_NRO": "0"},
            {"VTOY_SECURE_BOOT_POLICY": "1"},
            {"VTOY_WIN_UEFI_RES_LOCK": "3"},
        ],
        "theme": {
            "file": "/ventoy/theme/UniversalRescue/theme.txt",
            "gfxmode": "1024x768",
            "display_mode": "GUI",
        },
        "menu_alias": entries,
    }
    search_root = settings.get("search_root")
    if search_root is not None:
        if (
            not isinstance(search_root, str)
            or not search_root.startswith("/")
            or ".." in Path(search_root).parts
        ):
            raise RescueKitError("ventoy.search_root must be an absolute path without '..'.")
        if not safe_child(volume_root, search_root.lstrip("/")).is_dir():
            raise RescueKitError(f"Ventoy search root does not exist as a directory: {search_root}")
        config["control"].insert(0, {"VTOY_DEFAULT_SEARCH_ROOT": search_root})
    image_list = settings.get("image_list")
    image_blacklist = settings.get("image_blacklist")
    if image_list and image_blacklist:
        raise RescueKitError("Ventoy image_list and image_blacklist are mutually exclusive.")
    for key, value in (("image_list", image_list), ("image_blacklist", image_blacklist)):
        if value:
            if not isinstance(value, list):
                raise RescueKitError(f"ventoy.{key} must be an array of image paths.")
            for image in value:
                if not isinstance(image, str) or not image.startswith("/UniversalRescue/"):
                    raise RescueKitError(f"Every ventoy.{key} entry must be under /UniversalRescue/.")
                if " " in image or not image.isascii():
                    raise RescueKitError(
                        f"Ventoy {key} entries must not contain spaces or non-ASCII characters: {image}"
                    )
                if key == "image_list" and not safe_child(volume_root, image.lstrip("/")).is_file():
                    raise RescueKitError(f"Ventoy image_list entry does not exist: {image}")
            config[key] = value

    replacement_count: dict[str, int] = {}
    for key in ("conf_replace", "conf_replace_legacy", "conf_replace_uefi"):
        replacements = settings.get(key, [])
        if not replacements:
            continue
        if not isinstance(replacements, list):
            raise RescueKitError(f"ventoy.{key} must be an array of configuration replacements.")
        checked_replacements: list[dict[str, Any]] = []
        for item in replacements:
            if not isinstance(item, dict) or not {"iso", "org", "new"}.issubset(item):
                raise RescueKitError(f"Every ventoy.{key} entry needs iso, org, and new paths.")
            if set(item) - {"iso", "org", "new", "img"}:
                raise RescueKitError(f"ventoy.{key} entry contains unsupported fields.")
            iso = item["iso"]
            original = item["org"]
            replacement = item["new"]
            if not isinstance(iso, str) or not iso.startswith("/UniversalRescue/"):
                raise RescueKitError("Compatibility override ISO must be under /UniversalRescue/.")
            if " " in iso or not iso.isascii():
                raise RescueKitError("Compatibility override ISO paths must be ASCII and contain no spaces.")
            iso_path = safe_child(volume_root, iso.lstrip("/"))
            if not iso_path.is_file() or iso_path.suffix.casefold() != ".iso":
                raise RescueKitError(f"Compatibility override target is not an installed ISO: {iso}")
            if (
                not isinstance(original, str)
                or not original.startswith("/")
                or ".." in Path(original).parts
            ):
                raise RescueKitError("Compatibility override `org` must be a safe path inside the ISO.")
            if not isinstance(replacement, str) or not replacement.startswith("/ventoy/"):
                raise RescueKitError("Compatibility replacement files must be under /ventoy/.")
            replacement_path = safe_child(volume_root, replacement.lstrip("/"))
            if not replacement_path.is_file() or replacement_path.stat().st_size >= 2 * 1024 * 1024:
                raise RescueKitError(
                    "Compatibility replacement must exist and be smaller than Ventoy's 2 MB limit."
                )
            if "img" in item and item["img"] != 1:
                raise RescueKitError("Ventoy's systemd-boot image replacement flag, when used, must be 1.")
            replacement_count[iso] = replacement_count.get(iso, 0) + 1
            if replacement_count[iso] > 2:
                raise RescueKitError("Ventoy supports at most two configuration replacements per ISO.")
            checked_replacements.append(item)
        config[key] = checked_replacements

    persistence = settings.get("persistence", [])
    if persistence:
        checked: list[dict[str, Any]] = []
        for item in persistence:
            image = item.get("image", "")
            backend = item.get("backend", "")
            if not isinstance(image, str) or not image.startswith("/UniversalRescue/"):
                raise RescueKitError("Persistence image and backend must be under /UniversalRescue/.")
            image_path = safe_child(volume_root, image.lstrip("/"))
            backend_values = backend if isinstance(backend, list) else [backend]
            backend_paths = [
                safe_child(volume_root, value.lstrip("/"))
                for value in backend_values
                if isinstance(value, str) and value.startswith("/UniversalRescue/")
            ]
            if len(backend_paths) != len(backend_values):
                raise RescueKitError("Every persistence backend must be under /UniversalRescue/.")
            if not image_path.is_file() or not all(path.is_file() for path in backend_paths):
                raise RescueKitError(f"Persistence image or backend file is missing: {image}, {backend}")
            checked.append(item)
        config["persistence"] = checked
    return config


def render_config(config: dict[str, Any]) -> bytes:
    return (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _backup(path: Path, content: bytes) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = path.with_name(f"{path.name}.rescuekit-backup-{stamp}")
    sequence = 1
    while backup_path.exists():
        backup_path = path.with_name(f"{path.name}.rescuekit-backup-{stamp}-{sequence}")
        sequence += 1
    atomic_write_bytes(backup_path, content)
    LOG.warning("Preserved the previous Ventoy file at %s", backup_path)
    return backup_path


def write_ventoy_files(
    manifest: dict[str, Any],
    volume_root: Path,
    *,
    dry_run: bool = False,
    replace_existing: bool = False,
) -> list[Path]:
    config = build_config(manifest, volume_root)
    config_path = safe_child(volume_root, "ventoy/ventoy.json")
    theme_path = safe_child(volume_root, "ventoy/theme/UniversalRescue/theme.txt")
    marker_path = safe_child(volume_root, f"ventoy/{CONFIG_MARKER}")
    if marker_path.exists() and not marker_path.is_file():
        raise VentoyConfigConflict(f"RescueKit's Ventoy ownership marker is not a regular file: {marker_path}")
    config_bytes = render_config(config)
    theme_bytes = THEME_TEXT.encode("utf-8")
    marker: dict[str, Any] = {}
    if marker_path.is_file():
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            marker = {}

    for path, marker_key, desired in (
        (config_path, "config_sha256", config_bytes),
        (theme_path, "theme_sha256", theme_bytes),
    ):
        if not path.exists():
            continue
        current = path.read_bytes()
        if current == desired:
            continue
        known_managed = marker.get(marker_key) == _sha256_bytes(current)
        if known_managed:
            continue
        if not replace_existing:
            raise VentoyConfigConflict(
                f"Existing Ventoy file has user changes: {path}. "
                "Review it and rerun with --replace-config or --replace-existing to keep a backup and regenerate."
            )
        if path.is_symlink():
            raise RescueKitError(f"Refusing to replace a Ventoy symlink: {path}")
        if not dry_run:
            _backup(path, current)

    if not dry_run:
        atomic_write_bytes(config_path, config_bytes)
        atomic_write_bytes(theme_path, theme_bytes)
        atomic_write_json(
            marker_path,
            {
                "config_sha256": _sha256_bytes(config_bytes),
                "theme_sha256": _sha256_bytes(theme_bytes),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    return [config_path, theme_path]
