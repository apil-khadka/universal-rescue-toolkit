from __future__ import annotations

import copy
import json
import logging
import re
import shutil
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .common import (
    RescueKitError,
    atomic_write_bytes,
    atomic_write_json,
    require_https,
    safe_child,
    version_key,
)
from .download import import_component, install_component, sha256_file, sha256_tree
from .manifest import (
    DEFAULT_MANIFEST,
    component_map,
    load_manifest,
    load_target_manifest,
    save_manifest,
    validate_manifest,
)
from .storage import build_plan, component_ids, profile_reserve_bytes
from .usb import discover_storage, is_ventoy_root
from .ventoy import VentoyConfigConflict, write_ventoy_files

LOG = logging.getLogger("rescuekit")

DIRECTORIES = [
    "Operating_Systems/Windows",
    "Operating_Systems/Linux",
    "Windows_Recovery",
    "Linux_Recovery",
    "Backup_and_Recovery",
    "Partition_Tools",
    "Hardware_Diagnostics",
    "Network_and_Security",
    "PortableApps/Windows",
    "PortableApps/Linux",
    "Drivers",
    "Firmware",
    "Documentation",
    "Checksums",
    "Logs",
    ".staging",
]

SUPPORTED_IMAGE_SUFFIXES = {".iso", ".img", ".wim", ".efi", ".vhd", ".vhdx"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.text.append(data.strip())


def _plain_text(data: bytes) -> str:
    parser = _TextExtractor()
    parser.feed(data.decode("utf-8", errors="replace"))
    return "\n".join(parser.text)


def configure_logging(volume_root: Path, *, dry_run: bool = False) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if not dry_run:
        toolkit_root = volume_root / "UniversalRescue"
        log_path = toolkit_root / "Logs" / "rescuekit.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_path, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
        force=True,
    )


def _require_volume_root(path: Path) -> Path:
    try:
        root = path.expanduser().resolve(strict=True)
    except OSError as exc:
        raise RescueKitError(f"Mounted volume path does not exist: {path}") from exc
    if not root.is_dir():
        raise RescueKitError(f"Mounted volume path is not a directory: {root}")
    return root


def _copy_if_different(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise RescueKitError(f"Required project document is missing: {source}")
    content = source.read_bytes()
    if destination.is_symlink():
        raise RescueKitError(f"Refusing to overwrite a documentation symlink: {destination}")
    if destination.exists():
        if not destination.is_file():
            raise RescueKitError(f"Documentation target is not a regular file: {destination}")
        previous = destination.read_bytes()
        if previous == content:
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = destination.with_name(f"{destination.name}.rescuekit-backup-{stamp}")
        atomic_write_bytes(backup, previous)
        LOG.warning("Preserved the previous document at %s", backup)
    atomic_write_bytes(destination, content)


def initialize(
    volume_path: Path,
    profile: str,
    *,
    dry_run: bool = False,
    replace_config: bool = False,
) -> tuple[Path, dict[str, Any]]:
    volume_root = _require_volume_root(volume_path)
    ventoy_was_present = is_ventoy_root(volume_root)
    source_manifest = load_manifest(DEFAULT_MANIFEST)
    if profile not in source_manifest["profiles"]:
        raise RescueKitError(f"Unknown profile {profile!r}.")
    toolkit_root = safe_child(volume_root, "UniversalRescue")
    target_manifest_path = toolkit_root / "manifest.json"

    if target_manifest_path.exists():
        manifest, manifest_path = load_target_manifest(toolkit_root)
        LOG.info("Preserving existing component inventory at %s", manifest_path)
    else:
        manifest = copy.deepcopy(source_manifest)
        manifest_path = target_manifest_path

    manifest["active_profile"] = profile
    manifest["toolkit"].setdefault("ventoy_detected_at_init", ventoy_was_present)
    paths = [safe_child(toolkit_root, relative) for relative in DIRECTORIES]
    ventoy_paths = [
        safe_child(volume_root, "ventoy"),
        safe_child(volume_root, "ventoy/theme/UniversalRescue"),
    ]
    write_ventoy_files(
        manifest,
        volume_root,
        dry_run=True,
        replace_existing=replace_config,
    )
    if dry_run:
        LOG.info("Would create %d toolkit directories and write the selected profile manifest.", len(paths))
        LOG.info("Would generate Ventoy config at %s.", safe_child(volume_root, "ventoy/ventoy.json"))
        if not ventoy_was_present:
            LOG.warning("Ventoy was not detected at this mount point; install Ventoy separately before booting.")
        return toolkit_root, manifest

    for path in paths + ventoy_paths:
        path.mkdir(parents=True, exist_ok=True)
    if not target_manifest_path.exists():
        save_manifest(target_manifest_path, manifest)
    else:
        save_manifest(target_manifest_path, manifest)

    docs = Path(__file__).resolve().parent.parent / "docs"
    _copy_if_different(docs / "quick-reference.md", toolkit_root / "Documentation/QUICK_REFERENCE.md")
    _copy_if_different(docs / "research.md", toolkit_root / "Documentation/RESEARCH.md")
    _copy_if_different(docs / "tool-catalog.md", toolkit_root / "Documentation/TOOL_CATALOG.md")
    _copy_if_different(docs / "usb-readme.md", toolkit_root / "README.md")
    write_ventoy_files(manifest, volume_root, replace_existing=replace_config)
    write_inventory(volume_root, toolkit_root, manifest)
    if not ventoy_was_present:
        LOG.warning("Ventoy was not detected at this mount point; the manager did not install or format it.")
    LOG.info("Initialized %s using the %s profile.", toolkit_root, profile)
    return toolkit_root, manifest


def load_for_volume(volume_path: Path) -> tuple[Path, dict[str, Any], Path]:
    volume_root = _require_volume_root(volume_path)
    toolkit_root = safe_child(volume_root, "UniversalRescue")
    manifest, manifest_path = load_target_manifest(toolkit_root)
    if not manifest_path.exists():
        raise RescueKitError(
            f"Toolkit is not initialized at {toolkit_root}; run `rescuekit init --root <mounted-volume>` first."
        )
    return volume_root, manifest, manifest_path


def write_inventory(
    volume_root: Path,
    toolkit_root: Path,
    manifest: dict[str, Any],
    *,
    write_file: bool = True,
) -> dict[str, Any]:
    components: list[dict[str, Any]] = []
    managed_paths: set[str] = set()
    for component in manifest["components"]:
        installed = component.get("installed")
        record: dict[str, Any] = {
            "id": component["id"],
            "name": component["name"],
            "latest_available_version": component["latest_available_version"],
            "current_installed_version": component["current_installed_version"],
            "status": "not_installed",
            "path": None,
            "size_bytes": None,
            "sha256": None,
            "verification": None,
            "license": component["license"],
            "official_source": component["website"],
        }
        if installed:
            path_value = installed.get("path")
            record["path"] = path_value
            if path_value:
                managed_paths.add(path_value.replace("\\", "/"))
                try:
                    path = safe_child(volume_root, path_value)
                except RescueKitError:
                    record["status"] = "unsafe_manifest_path"
                else:
                    if not path.exists():
                        record["status"] = "missing"
                    else:
                        actual_digest = sha256_tree(path)
                        expected_payload = installed.get("payload_sha256")
                        record["size_bytes"] = (
                            path.stat().st_size if path.is_file() else sum(
                                item.stat().st_size
                                for item in path.rglob("*")
                                if item.is_file() and not item.is_symlink()
                            )
                        )
                        record["sha256"] = actual_digest
                        if expected_payload and actual_digest == expected_payload:
                            record["status"] = "verified"
                            record["verification"] = {
                                "source_sha256": installed.get("sha256"),
                                "payload_sha256": actual_digest,
                                "signature_fingerprint": installed.get("signature_fingerprint"),
                            }
                        else:
                            record["status"] = "changed"
                            record["verification"] = {
                                "expected_payload_sha256": expected_payload,
                                "actual_payload_sha256": actual_digest,
                            }
            else:
                record["status"] = "missing_path"
        components.append(record)

    unmanaged: list[dict[str, Any]] = []
    for file_path in toolkit_root.rglob("*"):
        if file_path.is_symlink() or not file_path.is_file() or file_path.suffix.casefold() not in SUPPORTED_IMAGE_SUFFIXES:
            continue
        if any(part.startswith(".") for part in file_path.relative_to(toolkit_root).parts):
            continue
        relative = file_path.relative_to(volume_root).as_posix()
        if relative in managed_paths:
            continue
        unmanaged.append(
            {
                "path": relative,
                "size_bytes": file_path.stat().st_size,
                "sha256": sha256_file(file_path),
                "status": "unmanaged_media",
            }
        )

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "profile": manifest.get("active_profile"),
        "reserve_bytes": manifest["toolkit"]["reserve_bytes"],
        "components": components,
        "unmanaged_media": unmanaged,
    }
    if write_file:
        destination = safe_child(toolkit_root, "Documentation/inventory.json")
        atomic_write_json(destination, result)
    return result


def _refresh_ventoy_config_if_safe(manifest: dict[str, Any], volume_root: Path) -> None:
    try:
        write_ventoy_files(manifest, volume_root)
    except VentoyConfigConflict as exc:
        LOG.warning(
            "Installed media is intact, but the existing Ventoy config was preserved: %s",
            exc,
        )


def verify_component(volume_path: Path, component_id: str) -> dict[str, Any]:
    volume_root, manifest, _ = load_for_volume(volume_path)
    catalog = component_map(manifest)
    if component_id not in catalog:
        raise RescueKitError(f"Unknown component ID: {component_id}")
    component = catalog[component_id]
    installed = component.get("installed")
    if not installed or not installed.get("path"):
        raise RescueKitError(f"{component_id} is not installed.")
    path = safe_child(volume_root, installed["path"])
    if not path.exists():
        raise RescueKitError(f"Installed payload is missing: {installed['path']}")
    actual = sha256_tree(path)
    expected = installed.get("payload_sha256")
    return {
        "component_id": component_id,
        "path": installed["path"],
        "expected_payload_sha256": expected,
        "actual_payload_sha256": actual,
        "verified": bool(expected and actual == expected),
    }


def install_one(
    volume_path: Path,
    component_id: str,
    *,
    dry_run: bool = False,
    allow_risky: bool = False,
    force: bool = False,
    profile: str | None = None,
) -> dict[str, Any] | None:
    volume_root = _require_volume_root(volume_path)
    toolkit_root, manifest, manifest_path = load_for_volume(volume_root)
    reserve_bytes = profile_reserve_bytes(manifest, profile, component_id)
    configure_logging(volume_root, dry_run=dry_run)
    installed = install_component(
        volume_root,
        toolkit_root,
        manifest,
        manifest_path,
        component_id,
        dry_run=dry_run,
        allow_risky=allow_risky,
        force=force,
        reserve_bytes=reserve_bytes,
    )
    if not dry_run:
        _refresh_ventoy_config_if_safe(manifest, volume_root)
        write_inventory(volume_root, toolkit_root, manifest)
    return installed


def update_one(
    volume_path: Path,
    component_id: str,
    *,
    dry_run: bool = False,
    allow_risky: bool = False,
    profile: str | None = None,
) -> dict[str, Any] | None:
    volume_root = _require_volume_root(volume_path)
    toolkit_root, manifest, manifest_path = load_for_volume(volume_root)
    reserve_bytes = profile_reserve_bytes(manifest, profile, component_id)
    configure_logging(volume_root, dry_run=dry_run)
    catalog = component_map(manifest)
    if component_id not in catalog:
        raise RescueKitError(f"Unknown component ID: {component_id}")
    component = catalog[component_id]
    if str(component.get("status", "")).startswith("excluded"):
        raise RescueKitError(
            f"{component_id} is excluded from managed updates until its security review is resolved."
        )
    release_check = component.get("release_check") or {}
    if release_check.get("type") == "github_release_asset" and not dry_run:
        from .download import fetch_small

        try:
            release = json.loads(fetch_small(release_check["url"]).decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise RescueKitError(f"GitHub returned invalid release metadata for {component_id}.") from exc
        if release.get("draft") or release.get("prerelease"):
            raise RescueKitError("Refusing to update from a draft or prerelease.")
        version = str(release.get(release_check.get("field", "tag_name"), "")).lstrip("v")
        if not version:
            raise RescueKitError("Official release metadata did not contain a version tag.")
        if version_key(version) > version_key(str(component["latest_available_version"])):
            resolve_github_release_asset(component, release, version)
            LOG.info("Resolved %s %s from the official GitHub release.", component_id, version)
        elif (component.get("installed") or {}).get("version") == version:
            LOG.info("%s is at the latest official release %s; verifying the installed payload.", component_id, version)
        else:
            LOG.info("%s catalog release %s is current; installing it.", component_id, version)
    elif release_check.get("type") == "versioned" and not dry_run:
        result = next(iter(check_updates(manifest, only=[component_id])), None)
        if not result or result["status"] in {"check_failed", "version_not_found"}:
            raise RescueKitError(
                f"Could not verify the current upstream version for {component_id}; refusing to update."
            )
        if result["status"] == "update_available":
            resolve_versioned_component(component, str(result["latest"]))
            validate_manifest(manifest)
            LOG.info("Resolved %s %s using manifest-approved official URL templates.", component_id, result["latest"])
        elif result.get("latest") != component["latest_available_version"]:
            raise RescueKitError(
                f"The catalog version for {component_id} is ahead of the official stable page; "
                "review the manifest before updating."
            )
    elif not dry_run and release_check:
        result = next(
            (
                item
                for item in check_updates(manifest, only=[component_id])
                if item["id"] == component_id
            ),
            None,
        )
        if result and result["status"] == "update_available":
            raise RescueKitError(
                f"{component_id} has a newer upstream release ({result['latest']}), but its source needs "
                "manual review. Update the manifest's URL, checksum, size, and license before retrying."
            )

    installed = install_component(
        volume_root,
        toolkit_root,
        manifest,
        manifest_path,
        component_id,
        dry_run=dry_run,
        allow_risky=allow_risky,
        reserve_bytes=reserve_bytes,
    )
    if not dry_run:
        _refresh_ventoy_config_if_safe(manifest, volume_root)
        write_inventory(volume_root, toolkit_root, manifest)
    return installed


def resolve_github_release_asset(
    component: dict[str, Any],
    release: dict[str, Any],
    version: str,
) -> None:
    release_check = component.get("release_check") or {}
    pattern = re.compile(release_check["asset_pattern"])
    matches = [
        asset
        for asset in release.get("assets", [])
        if pattern.fullmatch(asset.get("name", ""))
    ]
    if len(matches) != 1:
        available = ", ".join(asset.get("name", "") for asset in release.get("assets", []))
        raise RescueKitError(
            f"Could not select one approved asset for {component['id']} version {version}; "
            f"review upstream assets and update the manifest pattern. Assets: {available}"
        )
    asset = matches[0]
    digest = asset.get("digest", "")
    if not digest.startswith("sha256:"):
        raise RescueKitError("GitHub release asset has no SHA-256 digest; refusing automatic update.")
    asset_url = asset.get("browser_download_url", "")
    require_https(asset_url, field=f"{component['id']} release asset URL")
    asset_version_match = pattern.fullmatch(asset["name"])
    asset_version = asset_version_match.groupdict().get("version")
    if asset_version and asset_version != version:
        raise RescueKitError(
            f"Release tag {version} did not match selected asset version {asset_version}."
        )
    source = component["download_source"]
    source["url"] = asset_url
    source["download_page"] = release.get("html_url", release_check.get("url"))
    source["filename"] = asset["name"]
    source["sha256"] = digest.split(":", 1)[1].lower()
    source.pop("checksum_url", None)
    source.pop("signature", None)
    component["latest_available_version"] = version
    component["expected_size_bytes"] = int(asset["size"])
    component["size_is_estimate"] = False
    component["update_method"] = "Official GitHub stable release asset with API-published SHA-256 digest."


def resolve_versioned_component(component: dict[str, Any], version: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]*", version):
        raise RescueKitError(f"Unsafe upstream version string for {component['id']}: {version!r}")
    release_check = component.get("release_check") or {}
    templates = release_check.get("templates")
    if not isinstance(templates, dict):
        raise RescueKitError(f"{component['id']} has no approved versioned source templates.")
    source = component["download_source"]

    def render(key: str) -> Any:
        value = templates.get(key)
        if isinstance(value, str):
            return value.format(version=version)
        return value

    for key in (
        "url",
        "filename",
        "checksum_url",
        "checksum_filename",
        "output_filename",
        "archive_member",
        "archive_root",
    ):
        if key in templates:
            value = render(key)
            if value is None:
                if key == "checksum_filename":
                    source[key] = None
                else:
                    source.pop(key, None)
            else:
                source[key] = value
    if "signature_url" in templates:
        signature = source.get("signature")
        if not isinstance(signature, dict):
            raise RescueKitError(f"{component['id']} source template requires a signature object.")
        signature["url"] = render("signature_url")
        require_https(signature["url"], field=f"{component['id']} update signature URL")
    elif source.get("signature"):
        raise RescueKitError(
            f"{component['id']} has a signature but no versioned signature URL template."
        )

    source.pop("sha256", None)
    component["latest_available_version"] = version
    component["expected_size_bytes"] = int(
        release_check.get("size_budget_bytes", component["expected_size_bytes"])
    )
    component["size_is_estimate"] = True
    if "download_size_budget_bytes" in release_check:
        component["download_size_budget_bytes"] = int(release_check["download_size_budget_bytes"])
    component["update_method"] = (
        "Official versioned HTTPS source and checksum metadata from manifest-approved templates."
    )


def import_one(
    volume_path: Path,
    component_id: str,
    source_path: Path,
    *,
    profile: str | None = None,
    dry_run: bool = False,
    allow_risky: bool = False,
) -> dict[str, Any] | None:
    volume_root = _require_volume_root(volume_path)
    toolkit_root, manifest, manifest_path = load_for_volume(volume_root)
    reserve_bytes = profile_reserve_bytes(manifest, profile, component_id)
    configure_logging(volume_root, dry_run=dry_run)
    installed = import_component(
        volume_root,
        toolkit_root,
        manifest,
        manifest_path,
        component_id,
        source_path.expanduser().resolve(),
        reserve_bytes=reserve_bytes,
        dry_run=dry_run,
        allow_risky=allow_risky,
    )
    if not dry_run:
        _refresh_ventoy_config_if_safe(manifest, volume_root)
        write_inventory(volume_root, toolkit_root, manifest)
    return installed


def apply_profile(
    volume_path: Path,
    profile: str,
    *,
    selected: list[str] | None = None,
    dry_run: bool = False,
    allow_risky: bool = False,
) -> tuple[Any, list[str]]:
    volume_root = _require_volume_root(volume_path)
    toolkit_root, manifest, manifest_path = load_for_volume(volume_root)
    ids = component_ids(manifest, profile, selected)
    usage = shutil.disk_usage(volume_root)
    plan = build_plan(
        manifest,
        profile,
        available_bytes=usage.free,
        capacity_bytes=usage.total,
        selected=selected,
        data_root=volume_root,
    )
    if not plan.fits:
        raise RescueKitError(
            f"Profile does not preserve the {plan.reserve_bytes}-byte free-space reserve; "
            "remove optional components or use a larger volume."
        )
    if not allow_risky:
        risky = [
            component_id
            for component_id in ids
            if component_map(manifest)[component_id].get("risk_acknowledgement_required")
        ]
        if risky:
            raise RescueKitError(
                "This profile includes opt-in components that require --allow-risky after review: "
                + ", ".join(risky)
            )
    configure_logging(volume_root, dry_run=dry_run)
    manual: list[str] = []
    for component_id in ids:
        component = component_map(manifest)[component_id]
        if component["download_source"].get("manual"):
            manual.append(component_id)
            LOG.warning(
                "%s needs an official manual download/import; see %s.",
                component_id,
                component["download_source"]["download_page"],
            )
            continue
        install_component(
            volume_root,
            toolkit_root,
            manifest,
            manifest_path,
            component_id,
            dry_run=dry_run,
            allow_risky=allow_risky,
            reserve_bytes=plan.reserve_bytes,
        )
    if not dry_run:
        _refresh_ventoy_config_if_safe(manifest, volume_root)
        write_inventory(volume_root, toolkit_root, manifest)
    return plan, manual


def check_updates(
    manifest: dict[str, Any],
    *,
    dry_run: bool = False,
    only: list[str] | None = None,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for component in manifest["components"]:
        if only is not None and component["id"] not in only:
            continue
        config = component.get("release_check")
        result: dict[str, Any] = {
            "id": component["id"],
            "installed": component.get("current_installed_version"),
            "catalog": component.get("latest_available_version"),
            "latest": None,
            "status": "not_configured",
            "source": config.get("url") if config else None,
        }
        if not config:
            results.append(result)
            continue
        if dry_run:
            result["status"] = "not_checked_dry_run"
            results.append(result)
            continue
        try:
            from .download import fetch_small

            payload = fetch_small(config["url"], limit=5 * 1024 * 1024)
            if config["type"] in {"github_release", "github_release_asset"}:
                decoded = json.loads(payload.decode("utf-8"))
                latest = decoded.get(config.get("field", "tag_name"))
            elif config["type"] in {"regex", "versioned"}:
                text = _plain_text(payload)
                match = re.search(config["pattern"], text, re.IGNORECASE | re.MULTILINE)
                latest = match.group(1) if match else None
            else:
                raise RescueKitError(f"Unknown release-check type {config['type']!r}.")
            if not latest:
                result["status"] = "version_not_found"
            else:
                result["latest"] = str(latest)
                catalog_version = str(component.get("latest_available_version") or "")
                result["status"] = (
                    "update_available"
                    if version_key(str(latest)) > version_key(catalog_version)
                    else "current_or_ahead"
                )
        except (RescueKitError, json.JSONDecodeError, OSError) as exc:
            result["status"] = "check_failed"
            result["error"] = str(exc)
        results.append(result)
    return results


def update_catalog_versions(manifest: dict[str, Any], results: list[dict[str, Any]]) -> list[str]:
    """Report upstream changes without silently replacing trusted URLs or hashes."""
    changed: list[str] = []
    catalog = component_map(manifest)
    for result in results:
        if result["status"] != "update_available":
            continue
        component = catalog[result["id"]]
        LOG.warning(
            "%s has upstream version %s; catalog remains pinned at %s. "
            "Review the official release, URL, checksum, and license before editing the manifest.",
            result["id"],
            result["latest"],
            component["latest_available_version"],
        )
        changed.append(result["id"])
    return changed


def storage_plan(
    profile: str,
    *,
    root: Path | None = None,
    capacity_bytes: int | None = None,
    free_bytes: int | None = None,
    selected: list[str] | None = None,
) -> Any:
    if root:
        volume_root = _require_volume_root(root)
        toolkit_root = volume_root / "UniversalRescue"
        manifest, _ = load_target_manifest(toolkit_root)
        usage = shutil.disk_usage(volume_root)
        available = usage.free
        total = usage.total
    else:
        manifest = load_manifest()
        default_capacity = manifest["profiles"].get(profile, {}).get(
            "target_capacity_bytes",
            manifest["toolkit"]["default_capacity_bytes"],
        )
        total = capacity_bytes or default_capacity
        available = free_bytes if free_bytes is not None else total
    return build_plan(
        manifest,
        profile,
        available_bytes=available,
        capacity_bytes=total,
        selected=selected,
        data_root=root if root else None,
    )


def list_components(manifest: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    catalog = manifest or load_manifest()
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "version": item["latest_available_version"],
            "category": item["category"],
            "status": item["status"],
            "profiles": item["profiles"],
            "manual": bool(item["download_source"].get("manual")),
            "risk_acknowledgement_required": item["risk_acknowledgement_required"],
        }
        for item in catalog["components"]
    ]
