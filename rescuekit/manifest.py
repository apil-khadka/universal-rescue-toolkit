from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .common import RescueKitError, atomic_write_json, require_https

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = PROJECT_ROOT / "manifest.json"

COMPONENT_REQUIRED = {
    "id",
    "name",
    "description",
    "category",
    "current_installed_version",
    "latest_available_version",
    "website",
    "download_source",
    "expected_size_bytes",
    "license",
    "supported_architectures",
    "bios_compatibility",
    "uefi_compatibility",
    "secure_boot_compatibility",
    "installation_destination",
    "update_method",
    "dependencies",
    "known_limitations",
    "installed",
}
HEX_SHA256 = re.compile(r"^[a-fA-F0-9]{64}$")
OPENPGP_FINGERPRINT = re.compile(r"^(?:[a-fA-F0-9]{40}|[a-fA-F0-9]{64})$")
SAFE_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]*$")
SAFE_FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")


def load_manifest(path: Path | str | None = None) -> dict[str, Any]:
    manifest_path = Path(path) if path else DEFAULT_MANIFEST
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RescueKitError(f"Manifest not found: {manifest_path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise RescueKitError(f"Cannot read manifest {manifest_path}: {exc}") from exc
    validate_manifest(data)
    return data


def validate_manifest(data: dict[str, Any]) -> None:
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise RescueKitError("Manifest must be a JSON object with schema_version 1.")
    toolkit = data.get("toolkit")
    profiles = data.get("profiles")
    components = data.get("components")
    if not isinstance(toolkit, dict) or not isinstance(profiles, dict) or not isinstance(components, list):
        raise RescueKitError("Manifest must contain toolkit, profiles, and components.")
    if not isinstance(toolkit.get("reserve_bytes"), int) or toolkit["reserve_bytes"] < 0:
        raise RescueKitError("toolkit.reserve_bytes must be a non-negative integer.")

    ids: set[str] = set()
    for item in components:
        if not isinstance(item, dict):
            raise RescueKitError("Every component entry must be a JSON object.")
        missing = COMPONENT_REQUIRED - item.keys()
        if missing:
            raise RescueKitError(f"Component is missing required fields: {', '.join(sorted(missing))}")
        component_id = item["id"]
        if not isinstance(component_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", component_id):
            raise RescueKitError(f"Invalid component identifier: {component_id!r}")
        if component_id in ids:
            raise RescueKitError(f"Duplicate component identifier: {component_id}")
        ids.add(component_id)
        version = item["latest_available_version"]
        if not isinstance(version, str) or not SAFE_VERSION.fullmatch(version):
            raise RescueKitError(f"{component_id}: latest_available_version must be a safe path component.")
        if not isinstance(item["expected_size_bytes"], int) or item["expected_size_bytes"] < 0:
            raise RescueKitError(f"{component_id}: expected_size_bytes must be a non-negative integer.")
        destination = item["installation_destination"]
        if not isinstance(destination, str) or not destination or Path(destination).is_absolute():
            raise RescueKitError(f"{component_id}: installation_destination must be a relative path.")
        if ".." in Path(destination).parts:
            raise RescueKitError(f"{component_id}: installation_destination cannot contain '..'.")
        source = item["download_source"]
        if not isinstance(source, dict):
            raise RescueKitError(f"{component_id}: download_source must be an object.")
        source_url = source.get("url")
        if source_url is not None:
            require_https(source_url, field=f"{component_id} download URL")
        download_page = source.get("download_page")
        if download_page:
            require_https(download_page, field=f"{component_id} download page")
        if source.get("manual") and source_url is not None:
            raise RescueKitError(f"{component_id}: a manual source must not also specify a direct URL.")
        filename = source.get("filename")
        if filename is not None and (
            not isinstance(filename, str) or not SAFE_FILENAME.fullmatch(filename)
        ):
            raise RescueKitError(f"{component_id}: filename must be a safe single path component.")
        output_filename = source.get("output_filename")
        if output_filename is not None and (
            not isinstance(output_filename, str) or not SAFE_FILENAME.fullmatch(output_filename)
        ):
            raise RescueKitError(f"{component_id}: output_filename must be a safe single path component.")
        digest = source.get("sha256")
        if digest is not None and (not isinstance(digest, str) or not HEX_SHA256.fullmatch(digest)):
            raise RescueKitError(f"{component_id}: sha256 must be a 64-character hexadecimal digest.")
        if source.get("checksum_url"):
            require_https(source["checksum_url"], field=f"{component_id} checksum URL")
        artifact_type = source.get("artifact_type", "file")
        if artifact_type not in {"file", "zip_member", "zip_directory", "tar_bz2_directory"}:
            raise RescueKitError(f"{component_id}: unsupported artifact_type {artifact_type!r}.")
        if artifact_type == "zip_member" and not source.get("archive_member"):
            raise RescueKitError(f"{component_id}: zip_member requires archive_member.")
        for archive_field in ("archive_member", "archive_root"):
            archive_path = source.get(archive_field)
            if archive_path:
                archive_parts = Path(archive_path).parts
                if Path(archive_path).is_absolute() or ".." in archive_parts:
                    raise RescueKitError(f"{component_id}: {archive_field} cannot escape the archive root.")
        signature = source.get("signature")
        if signature:
            if not isinstance(signature, dict) or signature.get("target") not in {"artifact", "checksum"}:
                raise RescueKitError(f"{component_id}: signature target must be artifact or checksum.")
            if signature.get("format", "detached") not in {"detached", "cleartext"}:
                raise RescueKitError(f"{component_id}: signature format must be detached or cleartext.")
            require_https(signature.get("url", ""), field=f"{component_id} signature URL")
            require_https(signature.get("key_url", ""), field=f"{component_id} public key URL")
            if not OPENPGP_FINGERPRINT.fullmatch(signature.get("fingerprint", "")):
                raise RescueKitError(f"{component_id}: signature fingerprint must be hexadecimal.")
            if signature.get("target") == "checksum" and not source.get("checksum_url"):
                raise RescueKitError(f"{component_id}: checksum signatures require checksum_url.")
        for release_check in [item.get("release_check")]:
            if release_check and release_check.get("url"):
                require_https(release_check["url"], field=f"{component_id} release-check URL")
                if release_check.get("pattern"):
                    try:
                        re.compile(release_check["pattern"])
                    except re.error as exc:
                        raise RescueKitError(f"{component_id}: invalid release-check regex: {exc}") from exc
                if release_check.get("asset_pattern"):
                    try:
                        re.compile(release_check["asset_pattern"])
                    except re.error as exc:
                        raise RescueKitError(f"{component_id}: invalid asset regex: {exc}") from exc
                if release_check.get("type") == "versioned":
                    templates = release_check.get("templates")
                    if not isinstance(templates, dict):
                        raise RescueKitError(f"{component_id}: versioned release checks need templates.")
                    try:
                        candidate_url = templates["url"].format(version=version)
                        checksum_url = templates["checksum_url"].format(version=version)
                        candidate_filename = templates["filename"].format(version=version)
                    except (KeyError, AttributeError, ValueError) as exc:
                        raise RescueKitError(f"{component_id}: invalid versioned source template: {exc}") from exc
                    require_https(candidate_url, field=f"{component_id} versioned download URL")
                    require_https(checksum_url, field=f"{component_id} versioned checksum URL")
                    if not SAFE_FILENAME.fullmatch(candidate_filename):
                        raise RescueKitError(f"{component_id}: versioned filename is unsafe.")
                    if source.get("signature"):
                        signature_template = templates.get("signature_url")
                        if not isinstance(signature_template, str):
                            raise RescueKitError(f"{component_id}: signed versioned source needs signature_url.")
                        try:
                            signature_url = signature_template.format(version=version)
                        except (KeyError, ValueError) as exc:
                            raise RescueKitError(
                                f"{component_id}: invalid versioned signature URL template."
                            ) from exc
                        require_https(
                            signature_url,
                            field=f"{component_id} versioned signature URL",
                        )
                    for path_key in ("checksum_filename", "output_filename"):
                        value = templates.get(path_key)
                        try:
                            value = value.format(version=version) if isinstance(value, str) else value
                        except (KeyError, ValueError) as exc:
                            raise RescueKitError(
                                f"{component_id}: invalid versioned {path_key} template."
                            ) from exc
                        if value is not None and not SAFE_FILENAME.fullmatch(value):
                            raise RescueKitError(f"{component_id}: versioned {path_key} is unsafe.")
                    for path_key in ("archive_member", "archive_root"):
                        value = templates.get(path_key)
                        try:
                            value = value.format(version=version) if isinstance(value, str) else value
                        except (KeyError, ValueError) as exc:
                            raise RescueKitError(
                                f"{component_id}: invalid versioned {path_key} template."
                            ) from exc
                        if value and (Path(value).is_absolute() or ".." in Path(value).parts):
                            raise RescueKitError(f"{component_id}: versioned {path_key} is unsafe.")

    for profile_id, profile in profiles.items():
        if not isinstance(profile, dict) or not isinstance(profile.get("components"), list):
            raise RescueKitError(f"Profile {profile_id} must contain a components array.")
        target_capacity = profile.get("target_capacity_bytes")
        if target_capacity is not None and (not isinstance(target_capacity, int) or target_capacity <= 0):
            raise RescueKitError(f"Profile {profile_id} target capacity must be a positive byte count.")
        reserve = profile.get("reserve_bytes")
        if reserve is not None and (not isinstance(reserve, int) or reserve < 0):
            raise RescueKitError(f"Profile {profile_id} reserve must be a non-negative byte count.")
        if target_capacity is not None and reserve is not None and reserve > target_capacity:
            raise RescueKitError(f"Profile {profile_id} reserve cannot exceed its target capacity.")
        unknown = set(profile["components"]) - ids
        if unknown:
            raise RescueKitError(
                f"Profile {profile_id} refers to unknown components: {', '.join(sorted(unknown))}"
            )
    profile_ids = set(profiles)
    for component in components:
        unknown_profiles = set(component.get("profiles", [])) - profile_ids
        if unknown_profiles:
            raise RescueKitError(
                f"{component['id']} refers to unknown profiles: {', '.join(sorted(unknown_profiles))}"
            )


def component_map(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in data["components"]}


def load_target_manifest(data_root: Path) -> tuple[dict[str, Any], Path]:
    target_manifest = data_root / "manifest.json"
    if target_manifest.exists():
        return load_manifest(target_manifest), target_manifest
    return load_manifest(), target_manifest


def save_manifest(path: Path, data: dict[str, Any]) -> None:
    validate_manifest(data)
    atomic_write_json(path, data)
