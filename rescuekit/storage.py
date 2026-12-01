from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .common import RescueKitError, format_bytes, safe_child
from .manifest import component_map


@dataclass(frozen=True)
class StoragePlan:
    profile: str
    components: tuple[str, ...]
    required_bytes: int
    available_bytes: int
    capacity_bytes: int
    reserve_bytes: int
    projected_free_bytes: int
    fits: bool
    manual_components: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def component_ids(
    manifest: dict[str, Any],
    profile: str,
    selected: list[str] | None = None,
) -> list[str]:
    if profile == "custom":
        if not selected:
            raise RescueKitError("The custom profile needs --components with at least one component ID.")
        ids = selected
    else:
        profiles = manifest["profiles"]
        if profile not in profiles:
            raise RescueKitError(f"Unknown profile {profile!r}; choose one of: {', '.join(profiles)}.")
        ids = list(profiles[profile]["components"])
        if selected:
            ids = list(dict.fromkeys(ids + selected))
    available = component_map(manifest)
    unknown = [component_id for component_id in ids if component_id not in available]
    if unknown:
        raise RescueKitError(f"Unknown component IDs: {', '.join(unknown)}.")
    excluded = [
        component_id
        for component_id in ids
        if str(available[component_id].get("status", "")).startswith("excluded")
    ]
    if excluded:
        raise RescueKitError(f"Excluded components cannot be planned or installed: {', '.join(excluded)}.")
    return list(dict.fromkeys(ids))


def component_space_bytes(component: dict[str, Any]) -> int:
    source = component["download_source"]
    payload_bytes = component["expected_size_bytes"]
    download_bytes = source.get(
        "download_size_budget_bytes",
        component.get("download_size_budget_bytes", payload_bytes),
    )
    artifact_type = source.get("artifact_type", "file")
    if artifact_type in {"zip_member", "zip_directory", "tar_bz2_directory"}:
        return payload_bytes + download_bytes
    return max(payload_bytes, download_bytes)


def profile_reserve_bytes(
    manifest: dict[str, Any],
    profile: str | None,
    component_id: str | None = None,
) -> int:
    default_reserve = manifest["toolkit"]["reserve_bytes"]
    if profile is None:
        profile = manifest.get("active_profile")
        if profile is None:
            return default_reserve
    profile_config = manifest["profiles"].get(profile)
    if profile_config is None:
        raise RescueKitError(f"Unknown profile {profile!r}; choose one of: {', '.join(manifest['profiles'])}.")
    if profile != "custom" and component_id and component_id not in profile_config["components"]:
        raise RescueKitError(f"Component {component_id!r} is not part of the {profile!r} profile.")
    return profile_config.get("reserve_bytes", default_reserve)


def build_plan(
    manifest: dict[str, Any],
    profile: str,
    *,
    available_bytes: int,
    capacity_bytes: int,
    selected: list[str] | None = None,
    data_root: Path | None = None,
) -> StoragePlan:
    ids = component_ids(manifest, profile, selected)
    catalog = component_map(manifest)
    required = 0
    manual: list[str] = []
    for component_id in ids:
        component = catalog[component_id]
        installed = component.get("installed") or {}
        installed_version = component.get("current_installed_version")
        installed_path = installed.get("path")
        already_current = False
        if data_root is not None and installed_version == component["latest_available_version"] and installed_path:
            try:
                path = safe_child(data_root, installed_path)
                already_current = path.exists()
            except RescueKitError:
                already_current = False
        if not already_current:
            required += component_space_bytes(component)
        if component["download_source"].get("manual"):
            manual.append(component_id)
    reserve = profile_reserve_bytes(manifest, profile)
    projected_free = available_bytes - required
    fits = projected_free >= reserve
    return StoragePlan(
        profile=profile,
        components=tuple(ids),
        required_bytes=required,
        available_bytes=available_bytes,
        capacity_bytes=capacity_bytes,
        reserve_bytes=reserve,
        projected_free_bytes=projected_free,
        fits=fits,
        manual_components=tuple(manual),
    )


def format_plan(plan: StoragePlan) -> str:
    lines = [
        f"Profile: {plan.profile}",
        f"Components: {', '.join(plan.components)}",
        f"Estimated required space: {format_bytes(plan.required_bytes)}",
        f"Available before operation: {format_bytes(plan.available_bytes)}",
        f"Projected free after operation: {format_bytes(max(0, plan.projected_free_bytes))}",
        f"Required reserve: {format_bytes(plan.reserve_bytes)}",
        f"Fits reserve: {'yes' if plan.fits else 'NO'}",
    ]
    if plan.manual_components:
        lines.append(f"Manual official download/import required: {', '.join(plan.manual_components)}")
    if plan.projected_free_bytes < 0:
        lines.append(f"Short by: {format_bytes(-plan.projected_free_bytes)}")
    elif not plan.fits:
        lines.append(f"Reserve shortfall: {format_bytes(plan.reserve_bytes - plan.projected_free_bytes)}")
    return "\n".join(lines)
