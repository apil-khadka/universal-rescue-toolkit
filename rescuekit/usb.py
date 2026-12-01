from __future__ import annotations

import json
import platform
import plistlib
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .common import RescueKitError


@dataclass
class PartitionInfo:
    device: str | None
    filesystem: str | None
    label: str | None
    mountpoint: str | None
    size_bytes: int | None
    ventoy_detected: bool = False


@dataclass
class StorageDevice:
    device: str
    model: str | None
    transport: str | None
    size_bytes: int | None
    partitions: list[PartitionInfo] = field(default_factory=list)


def _run(command: list[str], *, timeout: int = 15) -> str:
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise RescueKitError(f"Required read-only inventory command not found: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RescueKitError(f"Storage inventory command timed out: {command[0]}") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RescueKitError(f"Storage inventory command failed ({command[0]}): {detail}") from exc
    return result.stdout


def _is_ventoy(mountpoint: str | None, label: str | None) -> bool:
    if label and label.casefold() == "ventoy":
        return True
    if not mountpoint:
        return False
    return is_ventoy_root(Path(mountpoint))


def _diskutil_info(identifier: str) -> dict[str, Any]:
    output = _run(["diskutil", "info", "-plist", f"/dev/{identifier}"])
    try:
        return plistlib.loads(output.encode("utf-8"))
    except Exception as exc:
        raise RescueKitError(f"Could not parse diskutil information for {identifier}: {exc}") from exc


def _discover_macos() -> list[StorageDevice]:
    output = _run(["diskutil", "list", "-plist", "external", "physical"])
    try:
        listing = plistlib.loads(output.encode("utf-8"))
    except Exception as exc:
        raise RescueKitError(f"Could not parse external disk list: {exc}") from exc
    found: list[StorageDevice] = []
    for disk in listing.get("AllDisksAndPartitions", []):
        identifier = disk.get("DeviceIdentifier")
        if not identifier:
            continue
        info = _diskutil_info(identifier)
        partitions: list[PartitionInfo] = []
        for partition in disk.get("Partitions", []):
            part_id = partition.get("DeviceIdentifier")
            part_info = _diskutil_info(part_id) if part_id else {}
            mountpoint = part_info.get("MountPoint")
            label = part_info.get("VolumeName")
            partitions.append(
                PartitionInfo(
                    device=part_id,
                    filesystem=part_info.get("FilesystemType") or part_info.get("FilesystemName"),
                    label=label,
                    mountpoint=mountpoint,
                    size_bytes=_int_or_none(part_info.get("TotalSize") or partition.get("Size")),
                    ventoy_detected=_is_ventoy(mountpoint, label),
                )
            )
        found.append(
            StorageDevice(
                device=identifier,
                model=info.get("MediaName") or disk.get("Content"),
                transport=info.get("BusProtocol") or info.get("DeviceLocation"),
                size_bytes=_int_or_none(info.get("TotalSize") or disk.get("Size")),
                partitions=partitions,
            )
        )
    return found


def _discover_linux() -> list[StorageDevice]:
    output = _run(
        [
            "lsblk",
            "--json",
            "--bytes",
            "--output",
            "NAME,PATH,TYPE,TRAN,RM,SIZE,FSTYPE,LABEL,MOUNTPOINTS,MODEL",
        ]
    )
    try:
        tree = json.loads(output)
    except json.JSONDecodeError as exc:
        raise RescueKitError(f"Could not parse lsblk output: {exc}") from exc
    found: list[StorageDevice] = []
    for disk in tree.get("blockdevices", []):
        transport = str(disk.get("tran") or "")
        removable = _bool_or_false(disk.get("rm"))
        if disk.get("type") != "disk" or (transport.casefold() != "usb" and not removable):
            continue
        parts: list[PartitionInfo] = []
        for child in disk.get("children") or []:
            mountpoints = child.get("mountpoints") or []
            mountpoint = next((value for value in mountpoints if value), None)
            label = child.get("label")
            parts.append(
                PartitionInfo(
                    device=child.get("path"),
                    filesystem=child.get("fstype"),
                    label=label,
                    mountpoint=mountpoint,
                    size_bytes=_int_or_none(child.get("size")),
                    ventoy_detected=_is_ventoy(mountpoint, label),
                )
            )
        found.append(
            StorageDevice(
                device=disk.get("path") or disk.get("name") or "unknown",
                model=disk.get("model"),
                transport=transport or ("removable" if removable else None),
                size_bytes=_int_or_none(disk.get("size")),
                partitions=parts,
            )
        )
    return found


def _discover_windows() -> list[StorageDevice]:
    executable = shutil.which("pwsh") or shutil.which("powershell")
    if not executable:
        raise RescueKitError("PowerShell was not found; USB discovery requires PowerShell on Windows.")
    script = r"""
$items = @()
foreach ($disk in Get-Disk -ErrorAction SilentlyContinue) {
  if ($disk.BusType.ToString() -ne 'USB') { continue }
  $parts = @()
  foreach ($part in (Get-Partition -DiskNumber $disk.Number -ErrorAction SilentlyContinue)) {
    $vol = $null
    if ($part.DriveLetter) { $vol = Get-Volume -DriveLetter $part.DriveLetter -ErrorAction SilentlyContinue }
    $mount = if ($part.DriveLetter) { "$($part.DriveLetter):\" } else { $null }
    $label = if ($vol) { $vol.FileSystemLabel } else { $null }
    $parts += [pscustomobject]@{
      device = $mount
      filesystem = if ($vol) { $vol.FileSystem } else { $null }
      label = $label
      mountpoint = $mount
      size_bytes = [long]$part.Size
      ventoy_detected = (($label -eq 'Ventoy') -or ((Test-Path (Join-Path $mount 'ventoy\ventoy.json'))))
    }
  }
  $items += [pscustomobject]@{
    device = "Disk $($disk.Number)"
    model = $disk.FriendlyName
    transport = $disk.BusType.ToString()
    size_bytes = [long]$disk.Size
    partitions = @($parts)
  }
}
ConvertTo-Json -InputObject @($items) -Depth 5 -Compress
"""
    output = _run([executable, "-NoProfile", "-NonInteractive", "-Command", script])
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError as exc:
        raise RescueKitError(f"Could not parse PowerShell storage inventory: {exc}") from exc
    if isinstance(parsed, dict):
        parsed = [parsed]
    return [
        StorageDevice(
            device=item.get("device", "unknown"),
            model=item.get("model"),
            transport=item.get("transport"),
            size_bytes=_int_or_none(item.get("size_bytes")),
            partitions=[
                PartitionInfo(
                    device=part.get("device"),
                    filesystem=part.get("filesystem"),
                    label=part.get("label"),
                    mountpoint=part.get("mountpoint"),
                    size_bytes=_int_or_none(part.get("size_bytes")),
                    ventoy_detected=bool(part.get("ventoy_detected")),
                )
                for part in item.get("partitions", [])
            ],
        )
        for item in parsed
    ]


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _bool_or_false(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value != 0
    return str(value).casefold() in {"1", "true", "yes"}


def discover_storage() -> list[StorageDevice]:
    system = platform.system()
    if system == "Darwin":
        return _discover_macos()
    if system == "Linux":
        return _discover_linux()
    if system == "Windows":
        return _discover_windows()
    raise RescueKitError(f"USB discovery is not implemented for {system}.")


def as_json(devices: list[StorageDevice]) -> list[dict[str, Any]]:
    return [asdict(device) for device in devices]


def is_ventoy_root(path: Path) -> bool:
    if path.name.casefold().startswith("ventoy"):
        return True
    if (path / "manifest.json").is_file() and (path / "pyproject.toml").is_file():
        return False
    config = path / "ventoy" / "ventoy.json"
    if not config.is_file():
        return False
    manifest_path = path / "UniversalRescue" / "manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            return bool(manifest.get("toolkit", {}).get("ventoy_detected_at_init", False))
        except (OSError, json.JSONDecodeError):
            return False
    return True
