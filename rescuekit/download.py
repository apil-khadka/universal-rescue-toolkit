from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tarfile
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO
from urllib.parse import urlparse

from .common import (
    RescueKitError,
    atomic_write_bytes,
    atomic_write_json,
    parse_sha256,
    safe_child,
)
from .manifest import component_map, save_manifest
from .storage import component_space_bytes

LOG = logging.getLogger("rescuekit")
USER_AGENT = "UniversalRescueToolkit/0.1"
CHUNK_SIZE = 1024 * 1024
METADATA_LIMIT = 2 * 1024 * 1024
MANAGED_MARKER = ".rescuekit-managed.json"
STAGING_MARKER = ".rescuekit-stage.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_tree(path: Path) -> str:
    if not path.is_dir():
        return sha256_file(path)
    digest = hashlib.sha256()
    for file_path in sorted(
        item
        for item in path.rglob("*")
        if item.is_file() and not item.is_symlink() and item.name != MANAGED_MARKER
    ):
        relative = file_path.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(bytes.fromhex(sha256_file(file_path)))
    return digest.hexdigest()


def _request(url: str, headers: dict[str, str] | None = None) -> urllib.request.Request:
    from .common import require_https

    require_https(url)
    request_headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
    if headers:
        request_headers.update(headers)
    return urllib.request.Request(url, headers=request_headers)


def _assert_https_final(response: Any, original_url: str) -> None:
    final_url = response.geturl()
    if urlparse(final_url).scheme != "https":
        raise RescueKitError(f"Refusing insecure HTTP redirect from {original_url} to {final_url}.")


def fetch_small(url: str, *, limit: int = METADATA_LIMIT) -> bytes:
    try:
        with urllib.request.urlopen(_request(url), timeout=45) as response:
            _assert_https_final(response, url)
            content = response.read(limit + 1)
    except (OSError, urllib.error.URLError) as exc:
        raise RescueKitError(f"Could not fetch official metadata from {url}: {exc}") from exc
    if len(content) > limit:
        raise RescueKitError(f"Metadata response exceeded the {limit}-byte safety limit: {url}")
    return content


def _gpg_verify(
    data_path: Path,
    signature_url: str,
    key_url: str,
    expected_fingerprint: str,
    scratch_dir: Path,
    signature_format: str = "detached",
) -> str:
    executable = shutil.which("gpg")
    if not executable:
        raise RescueKitError(
            "This component has an official signature configured, but GnuPG is unavailable. "
            "Install GnuPG, then retry; the component will not be marked verified without it."
        )
    if signature_format not in {"detached", "cleartext"}:
        raise RescueKitError(f"Unsupported signature format: {signature_format}")
    signature_path = scratch_dir / "source-signature.asc"
    key_path = scratch_dir / "source-signing-key"
    home = scratch_dir / "gpg-home"
    home.mkdir(parents=True, exist_ok=True)
    if signature_format == "detached":
        atomic_write_bytes(signature_path, fetch_small(signature_url))
    atomic_write_bytes(key_path, fetch_small(key_url))

    imported = subprocess.run(
        [executable, "--batch", "--homedir", str(home), "--import", str(key_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if imported.returncode != 0:
        raise RescueKitError(f"GnuPG could not import the configured public key: {imported.stderr.strip()}")

    listed = subprocess.run(
        [executable, "--batch", "--homedir", str(home), "--with-colons", "--fingerprint"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    fingerprints = {
        line.split(":")[9].upper()
        for line in listed.stdout.splitlines()
        if line.startswith("fpr:") and len(line.split(":")) > 9
    }
    expected = expected_fingerprint.upper().replace(" ", "")
    if expected not in fingerprints:
        raise RescueKitError(
            f"Downloaded signing key fingerprint did not match the pinned value {expected_fingerprint}."
        )

    verify_command = [
        executable,
        "--batch",
        "--homedir",
        str(home),
        "--status-fd",
        "1",
        "--verify",
    ]
    if signature_format == "detached":
        verify_command.extend([str(signature_path), str(data_path)])
    else:
        verify_command.append(str(data_path))
    verified = subprocess.run(
        verify_command,
        capture_output=True,
        text=True,
        timeout=60,
    )
    valid_lines = [
        line.split()
        for line in verified.stdout.splitlines()
        if line.startswith("[GNUPG:] VALIDSIG ")
    ]
    if verified.returncode != 0 or not valid_lines:
        detail = (verified.stderr or verified.stdout).strip()
        raise RescueKitError(f"GnuPG signature verification failed: {detail}")
    for fields in valid_lines:
        signer_fingerprints = {part.upper() for part in fields[2:]}
        if expected in signer_fingerprints:
            return expected
    raise RescueKitError(
        f"Signature was valid but did not chain to the pinned signer {expected_fingerprint}."
    )


def _source_digest(
    component: dict[str, Any],
    source: dict[str, Any],
    staging_dir: Path,
) -> tuple[str, str | None]:
    configured = source.get("sha256")
    sidecar_url = source.get("checksum_url")
    signature = source.get("signature")
    signature_result: str | None = None

    if sidecar_url:
        checksum_path = staging_dir / "official-checksum.txt"
        checksum_bytes = fetch_small(sidecar_url)
        atomic_write_bytes(checksum_path, checksum_bytes)
        if signature and signature.get("target") == "checksum":
            signature_result = _gpg_verify(
                checksum_path,
                signature["url"],
                signature["key_url"],
                signature["fingerprint"],
                staging_dir,
                signature.get("format", "detached"),
            )
        selected_filename = (
            source.get("checksum_filename")
            if "checksum_filename" in source
            else source.get("filename")
        )
        remote_digest = parse_sha256(checksum_bytes.decode("utf-8", errors="replace"), selected_filename)
        if configured and remote_digest != configured.lower():
            raise RescueKitError(
                f"{component['id']}: official checksum sidecar changed from the manifest value; "
                "refresh the manifest after reviewing the upstream release."
            )
        configured = remote_digest

    if not configured:
        raise RescueKitError(
            f"{component['id']} has no trusted SHA-256 value or checksum URL; refusing to install it."
        )
    return configured.lower(), signature_result


def _resume_metadata(part_path: Path) -> Path:
    return part_path.with_name(part_path.name + ".meta.json")


def _prepare_stage(stage_dir: Path, component_id: str, version: str) -> None:
    stage_dir.mkdir(parents=True, exist_ok=True)
    marker = stage_dir / STAGING_MARKER
    if marker.is_symlink():
        raise RescueKitError(f"Refusing to follow a staging marker symlink: {marker}")
    if marker.exists():
        try:
            existing = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RescueKitError(f"Staging ownership marker is unreadable at {marker}.") from exc
        if existing != {"component_id": component_id, "version": version}:
            raise RescueKitError(f"Staging directory is owned by a different component: {stage_dir}")
    else:
        atomic_write_json(marker, {"component_id": component_id, "version": version})


def _cleanup_successful_stage(stage_dir: Path, component_id: str, version: str) -> None:
    marker = stage_dir / STAGING_MARKER
    try:
        owner = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        LOG.warning("Kept staging directory %s because its ownership marker is missing.", stage_dir)
        return
    if owner != {"component_id": component_id, "version": version}:
        LOG.warning("Kept staging directory %s because its ownership marker did not match.", stage_dir)
        return

    known_files = [
        "download.part",
        "download.part.meta.json",
        "official-checksum.txt",
        "source-signature.asc",
        "source-signing-key",
    ]
    for name in known_files:
        (stage_dir / name).unlink(missing_ok=True)
    for name in ("extracted", "gpg-home"):
        path = stage_dir / name
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
    marker.unlink(missing_ok=True)
    try:
        stage_dir.rmdir()
    except OSError:
        LOG.info("Kept non-empty manager staging directory %s.", stage_dir)


def _clear_partial(part_path: Path) -> None:
    part_path.unlink(missing_ok=True)
    _resume_metadata(part_path).unlink(missing_ok=True)


def _load_resume_metadata(part_path: Path) -> dict[str, Any]:
    try:
        value = json.loads(_resume_metadata(part_path).read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def download_to_part(
    url: str,
    part_path: Path,
    *,
    max_bytes: int,
    resume: bool = True,
    reserve_bytes: int = 0,
    restart_overhead_bytes: int = 0,
) -> tuple[Path, int]:
    part_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path = _resume_metadata(part_path)
    if part_path.is_symlink() or meta_path.is_symlink():
        raise RescueKitError(f"Refusing to write through a staging symlink: {part_path}")
    metadata = _load_resume_metadata(part_path)
    if part_path.exists() and metadata.get("url") != url:
        LOG.warning("Discarding an incomplete staging file whose source URL changed.")
        _clear_partial(part_path)

    existing = part_path.stat().st_size if part_path.exists() else 0
    if existing > max_bytes:
        raise RescueKitError(
            f"Partial download is larger than the manifest budget ({existing} > {max_bytes} bytes)."
        )
    headers: dict[str, str] = {}
    if resume and existing:
        headers["Range"] = f"bytes={existing}-"
        validator = metadata.get("etag") or metadata.get("last_modified")
        if validator:
            headers["If-Range"] = validator

    try:
        response = urllib.request.urlopen(_request(url, headers), timeout=60)
    except urllib.error.HTTPError as exc:
        if exc.code == 416 and existing:
            _clear_partial(part_path)
            return download_to_part(url, part_path, max_bytes=max_bytes, resume=False)
        raise RescueKitError(f"Download request failed for {url}: HTTP {exc.code}") from exc
    except (OSError, urllib.error.URLError) as exc:
        raise RescueKitError(f"Download could not start for {url}: {exc}") from exc

    with response:
        _assert_https_final(response, url)
        status = getattr(response, "status", response.getcode())
        content_range = response.headers.get("Content-Range", "")
        if status == 206:
            match = re.match(r"bytes\s+(\d+)-\d+/(?:\d+|\*)", content_range, re.IGNORECASE)
            if not match or int(match.group(1)) != existing:
                raise RescueKitError(f"Server returned an invalid HTTP Range response for {url}.")
            mode = "ab"
            prefix = existing
        elif status == 200:
            mode = "wb"
            prefix = 0
        else:
            raise RescueKitError(f"Unexpected HTTP status {status} while downloading {url}.")

        content_length_header = response.headers.get("Content-Length")
        response_length = int(content_length_header) if content_length_header and content_length_header.isdigit() else None
        declared_total = prefix + response_length if response_length is not None else None
        if declared_total is not None and declared_total > max_bytes:
            raise RescueKitError(
                f"Upstream file size {declared_total} exceeds the manifest budget {max_bytes}."
            )
        if status == 200 and existing:
            restart_size = response_length if response_length is not None else max_bytes
            free = shutil.disk_usage(part_path.parent).free
            if free + existing - restart_size - restart_overhead_bytes < reserve_bytes:
                raise RescueKitError(
                    f"The server does not support resuming this partial download, and restarting it "
                    f"would violate the {reserve_bytes}-byte free-space reserve. The partial file was kept."
                )
        elif status == 206:
            free = shutil.disk_usage(part_path.parent).free
            resume_size = response_length if response_length is not None else max_bytes - existing
            if free - resume_size - restart_overhead_bytes < reserve_bytes:
                raise RescueKitError(
                    f"Resuming this download would violate the {reserve_bytes}-byte free-space reserve."
                )

        meta = {
            "url": url,
            "etag": response.headers.get("ETag"),
            "last_modified": response.headers.get("Last-Modified"),
        }
        atomic_write_json(meta_path, meta)
        try:
            with part_path.open(mode) as output:
                while True:
                    chunk = response.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    output.write(chunk)
                    if output.tell() > max_bytes:
                        raise RescueKitError(f"Download exceeded its manifest budget of {max_bytes} bytes.")
                output.flush()
                os.fsync(output.fileno())
        except Exception:
            raise

    final_size = part_path.stat().st_size
    if final_size > max_bytes:
        raise RescueKitError(f"Downloaded file is larger than its manifest budget ({final_size} bytes).")
    if declared_total is not None and final_size != declared_total:
        raise RescueKitError(
            f"Download is incomplete: received {final_size} bytes, expected {declared_total}; "
            "retry to resume the partial file."
        )
    return part_path, final_size


def _safe_archive_target(extract_root: Path, member_name: str) -> Path:
    pure = PurePosixPath(member_name.replace("\\", "/"))
    if pure.is_absolute() or any(part in {"..", ""} for part in pure.parts):
        raise RescueKitError(f"Archive contains an unsafe path: {member_name!r}")
    target = extract_root.joinpath(*pure.parts)
    try:
        target.resolve().relative_to(extract_root.resolve())
    except ValueError as exc:
        raise RescueKitError(f"Archive path escaped the staging directory: {member_name!r}") from exc
    return target


def _copy_limited(source: BinaryIO, destination: Path, remaining: int) -> int:
    destination.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with destination.open("wb") as output:
        while True:
            chunk = source.read(CHUNK_SIZE)
            if not chunk:
                break
            written += len(chunk)
            if written > remaining:
                raise RescueKitError("Archive expansion exceeded its configured size ceiling.")
            output.write(chunk)
    return written


def _extract_archive(
    archive_path: Path,
    source: dict[str, Any],
    component: dict[str, Any],
    staging_dir: Path,
) -> Path:
    artifact_type = source.get("artifact_type")
    extract_root = staging_dir / "extracted"
    if extract_root.is_symlink():
        raise RescueKitError(f"Refusing to extract through a staging symlink: {extract_root}")
    if extract_root.exists():
        shutil.rmtree(extract_root)
    extract_root.mkdir(parents=True, exist_ok=True)
    max_bytes = int(source.get("max_extracted_bytes", component["expected_size_bytes"]))
    if artifact_type == "zip_member":
        member_name = source["archive_member"]
        try:
            with zipfile.ZipFile(archive_path) as archive:
                info = archive.getinfo(member_name)
                mode = (info.external_attr >> 16) & 0xFFFF
                if info.is_dir() or (mode & 0o170000) == 0o120000:
                    raise RescueKitError("The selected ZIP member is not a regular file.")
                target = _safe_archive_target(extract_root, source["output_filename"])
                with archive.open(info) as member:
                    _copy_limited(member, target, max_bytes)
        except (KeyError, zipfile.BadZipFile, OSError) as exc:
            raise RescueKitError(f"Could not safely extract the verified ZIP member: {exc}") from exc
        return target

    total = 0
    if artifact_type == "zip_directory":
        try:
            with zipfile.ZipFile(archive_path) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    mode = (info.external_attr >> 16) & 0xFFFF
                    if (mode & 0o170000) == 0o120000:
                        continue
                    target = _safe_archive_target(extract_root, info.filename)
                    with archive.open(info) as member:
                        total += _copy_limited(member, target, max_bytes - total)
        except (zipfile.BadZipFile, OSError) as exc:
            raise RescueKitError(f"Could not safely extract the verified ZIP archive: {exc}") from exc
    elif artifact_type == "tar_bz2_directory":
        try:
            with tarfile.open(archive_path, mode="r:bz2") as archive:
                for member in archive:
                    if not member.isfile():
                        continue
                    target = _safe_archive_target(extract_root, member.name)
                    stream = archive.extractfile(member)
                    if stream is None:
                        raise RescueKitError(f"Archive member could not be read: {member.name}")
                    with stream:
                        total += _copy_limited(stream, target, max_bytes - total)
        except (tarfile.TarError, OSError) as exc:
            raise RescueKitError(f"Could not safely extract the verified tar.bz2 archive: {exc}") from exc
    else:
        raise RescueKitError(f"Unsupported archive type: {artifact_type}")

    archive_root_template = source.get("archive_root")
    if not archive_root_template:
        return extract_root
    archive_root_name = archive_root_template.format(version=component["latest_available_version"])
    root = _safe_archive_target(extract_root, archive_root_name)
    if not root.is_dir():
        raise RescueKitError(f"Expected archive root directory is missing: {archive_root_name}")
    return root


def _remove_old_install(volume_root: Path, old: dict[str, Any] | None, component_id: str) -> None:
    if not old or not old.get("path"):
        return
    old_path = safe_child(volume_root, old["path"])
    if not old_path.exists():
        return
    if old_path.is_file():
        old_path.unlink()
        return
    marker = old_path / MANAGED_MARKER
    try:
        record = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        LOG.warning("Kept old directory %s because its manager ownership marker is missing.", old_path)
        return
    if record.get("component_id") != component_id or record.get("version") != old.get("version"):
        LOG.warning("Kept old directory %s because its ownership marker did not match.", old_path)
        return
    shutil.rmtree(old_path)


def _receipt(
    component: dict[str, Any],
    *,
    source_url: str,
    source_sha256: str,
    payload_sha256: str,
    signature_fingerprint: str | None,
    installed_path: str,
    source_size_bytes: int,
    payload_size_bytes: int,
) -> dict[str, Any]:
    return {
        "component_id": component["id"],
        "name": component["name"],
        "version": component["latest_available_version"],
        "source_url": source_url,
        "source_sha256": source_sha256,
        "source_size_bytes": source_size_bytes,
        "payload_sha256": payload_sha256,
        "payload_size_bytes": payload_size_bytes,
        "signature_fingerprint": signature_fingerprint,
        "installed_path": installed_path,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


def _publish(
    volume_root: Path,
    toolkit_root: Path,
    manifest: dict[str, Any],
    manifest_path: Path,
    component: dict[str, Any],
    source: dict[str, Any],
    staged_artifact: Path,
    source_sha256: str,
    signature_fingerprint: str | None,
) -> dict[str, Any]:
    version = component["latest_available_version"]
    source_size_bytes = staged_artifact.stat().st_size
    destination_root = safe_child(toolkit_root, component["installation_destination"])
    version_root = safe_child(destination_root, version)
    artifact_type = source.get("artifact_type", "file")
    if artifact_type == "file":
        filename = source.get("filename")
        if not filename or Path(filename).name != filename:
            raise RescueKitError(f"{component['id']}: filename must be a single safe path component.")
        final_path = safe_child(version_root, filename)
        version_root.mkdir(parents=True, exist_ok=True)
        output_path = staged_artifact
    elif artifact_type == "zip_member":
        output_path = _extract_archive(staged_artifact, source, component, staged_artifact.parent)
        filename = Path(output_path).name
        final_path = safe_child(version_root, filename)
        version_root.mkdir(parents=True, exist_ok=True)
    elif artifact_type in {"zip_directory", "tar_bz2_directory"}:
        extracted_root = _extract_archive(staged_artifact, source, component, staged_artifact.parent)
        version_root.parent.mkdir(parents=True, exist_ok=True)
        final_path = version_root
        output_path = extracted_root
    else:
        raise RescueKitError(f"{component['id']}: unsupported artifact type {artifact_type!r}.")

    old_install = component.get("installed")
    replace_backup: Path | None = None
    if final_path.exists():
        if old_install and old_install.get("path"):
            recorded = safe_child(volume_root, old_install["path"])
            if recorded == final_path:
                replace_backup = final_path.with_name(final_path.name + ".rescuekit-old")
                if replace_backup.exists():
                    raise RescueKitError(f"Refusing to overwrite existing backup path {replace_backup}.")
                os.replace(final_path, replace_backup)
            else:
                raise RescueKitError(f"Refusing to overwrite an untracked file or directory: {final_path}")
        else:
            raise RescueKitError(f"Refusing to overwrite untracked content: {final_path}")

    try:
        os.replace(output_path, final_path)
    except Exception:
        if replace_backup and replace_backup.exists() and not final_path.exists():
            os.replace(replace_backup, final_path)
        raise

    if final_path.is_dir():
        atomic_write_json(
            final_path / MANAGED_MARKER,
            {"component_id": component["id"], "version": version},
        )
    payload_sha256 = sha256_tree(final_path)
    payload_size_bytes = (
        final_path.stat().st_size
        if final_path.is_file()
        else sum(
            item.stat().st_size
            for item in final_path.rglob("*")
            if item.is_file() and not item.is_symlink()
        )
    )
    relative_path = final_path.relative_to(volume_root.resolve()).as_posix()
    installed = {
        "version": version,
        "path": relative_path,
        "sha256": source_sha256,
        "source_size_bytes": source_size_bytes,
        "payload_sha256": payload_sha256,
        "payload_size_bytes": payload_size_bytes,
        "signature_fingerprint": signature_fingerprint,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }
    component["current_installed_version"] = version
    component["installed"] = installed
    try:
        save_manifest(manifest_path, manifest)
    except Exception:
        LOG.error("The verified payload is installed, but the manifest could not be updated.")
        raise

    receipt_dir = safe_child(toolkit_root, "Checksums")
    receipt_path = receipt_dir / f"{component['id']}-{version}.json"
    atomic_write_json(
        receipt_path,
        _receipt(
            component,
            source_url=source.get("url") or source.get("download_page", "manual import"),
            source_sha256=source_sha256,
            payload_sha256=payload_sha256,
            signature_fingerprint=signature_fingerprint,
            installed_path=relative_path,
            source_size_bytes=source_size_bytes,
            payload_size_bytes=payload_size_bytes,
        ),
    )

    if replace_backup and replace_backup.exists():
        if replace_backup.is_file():
            replace_backup.unlink()
        else:
            # Only the exact prior, manifest-tracked directory is eligible for cleanup.
            _remove_old_install(
                volume_root,
                {**(old_install or {}), "path": replace_backup.relative_to(volume_root).as_posix()},
                component["id"],
            )
    if old_install and old_install.get("path") != relative_path:
        _remove_old_install(volume_root, old_install, component["id"])
    return installed


def _check_space(
    volume_root: Path,
    component: dict[str, Any],
    reserve_bytes: int,
    part_path: Path,
) -> None:
    free = shutil.disk_usage(volume_root).free
    source = component["download_source"]
    download_budget = int(
        source.get(
            "download_size_budget_bytes",
            component.get("download_size_budget_bytes", component["expected_size_bytes"]),
        )
    )
    payload_budget = component["expected_size_bytes"]
    partial = 0
    if part_path.is_file() and not part_path.is_symlink():
        partial = min(part_path.stat().st_size, download_budget)
    artifact_type = source.get("artifact_type", "file")
    if artifact_type in {"zip_member", "zip_directory", "tar_bz2_directory"}:
        needed = max(0, download_budget - partial) + payload_budget
    else:
        needed = max(0, max(download_budget, payload_budget) - partial)
    if free - needed < reserve_bytes:
        raise RescueKitError(
            f"Not enough free space for {component['id']}: need about {needed} bytes and must keep "
            f"{reserve_bytes} bytes free; current free space is {free} bytes."
        )


def install_component(
    volume_root: Path,
    toolkit_root: Path,
    manifest: dict[str, Any],
    manifest_path: Path,
    component_id: str,
    *,
    dry_run: bool = False,
    allow_risky: bool = False,
    force: bool = False,
    reserve_bytes: int | None = None,
) -> dict[str, Any] | None:
    catalog = component_map(manifest)
    if component_id not in catalog:
        raise RescueKitError(f"Unknown component ID: {component_id}")
    component = catalog[component_id]
    source = component["download_source"]
    if str(component.get("status", "")).startswith("excluded"):
        raise RescueKitError(
            f"{component_id} is excluded from managed installation: "
            "review the security and licensing notes before changing its manifest status."
        )
    if source.get("manual"):
        raise RescueKitError(
            f"{component_id} must be downloaded from its official page and imported with the import command."
        )
    if not source.get("url"):
        raise RescueKitError(f"{component_id} has no direct official download URL.")
    if component.get("risk_acknowledgement_required") and not allow_risky:
        raise RescueKitError(
            f"{component_id} is opt-in and requires --allow-risky after reviewing its listed limitations."
        )

    old = component.get("installed")
    if (
        not force
        and old
        and old.get("version") == component["latest_available_version"]
        and old.get("path")
    ):
        existing_path = safe_child(volume_root, old["path"])
        if existing_path.exists() and old.get("payload_sha256"):
            if sha256_tree(existing_path) == old["payload_sha256"]:
                LOG.info("%s %s is already installed and verified.", component_id, old["version"])
                return old
            LOG.warning("%s changed after installation; it will be downloaded again.", component_id)

    version = component["latest_available_version"]
    stage_dir = safe_child(toolkit_root, f".staging/{component_id}-{version}")
    part_path = stage_dir / "download.part"
    reserve = manifest["toolkit"]["reserve_bytes"] if reserve_bytes is None else reserve_bytes
    _check_space(volume_root, component, reserve, part_path)
    if dry_run:
        LOG.info("Would download %s from %s", component_id, source["url"])
        LOG.info("Would verify SHA-256 and configured signature before publishing.")
        return None

    _prepare_stage(stage_dir, component_id, version)
    expected_digest, signature_fingerprint = _source_digest(component, source, stage_dir)
    max_download = int(
        source.get(
            "download_size_budget_bytes",
            component.get("download_size_budget_bytes", component["expected_size_bytes"]),
        )
    )
    _, downloaded_size = download_to_part(
        source["url"],
        part_path,
        max_bytes=max_download,
        resume=source.get("resume", True),
        reserve_bytes=reserve,
        restart_overhead_bytes=(
            component["expected_size_bytes"]
            if source.get("artifact_type") in {"zip_member", "zip_directory", "tar_bz2_directory"}
            else 0
        ),
    )
    actual_digest = sha256_file(part_path)
    if actual_digest != expected_digest:
        raise RescueKitError(
            f"SHA-256 mismatch for {component_id}: expected {expected_digest}, received {actual_digest}. "
            "The file remains in staging for diagnosis and will not be installed."
        )
    if not component.get("size_is_estimate", False) and component["expected_size_bytes"] != downloaded_size:
        raise RescueKitError(
            f"Size mismatch for {component_id}: manifest expects {component['expected_size_bytes']} bytes, "
            f"received {downloaded_size} bytes."
        )
    signature = source.get("signature")
    if signature and signature.get("target") == "artifact":
        signature_fingerprint = _gpg_verify(
            part_path,
            signature["url"],
            signature["key_url"],
            signature["fingerprint"],
            stage_dir,
        )

    source["sha256"] = expected_digest
    installed = _publish(
        volume_root,
        toolkit_root,
        manifest,
        manifest_path,
        component,
        source,
        part_path,
        actual_digest,
        signature_fingerprint,
    )
    _cleanup_successful_stage(stage_dir, component_id, version)
    LOG.info("Installed %s %s at %s", component_id, version, installed["path"])
    return installed


def import_component(
    volume_root: Path,
    toolkit_root: Path,
    manifest: dict[str, Any],
    manifest_path: Path,
    component_id: str,
    source_path: Path,
    *,
    dry_run: bool = False,
    allow_risky: bool = False,
    reserve_bytes: int | None = None,
) -> dict[str, Any] | None:
    catalog = component_map(manifest)
    if component_id not in catalog:
        raise RescueKitError(f"Unknown component ID: {component_id}")
    component = catalog[component_id]
    source = component["download_source"]
    if str(component.get("status", "")).startswith("excluded"):
        raise RescueKitError(
            f"{component_id} is excluded from managed installation: "
            "review the security and licensing notes before changing its manifest status."
        )
    if not source.get("manual"):
        raise RescueKitError(f"{component_id} is not configured for manual import.")
    if component.get("risk_acknowledgement_required") and not allow_risky:
        raise RescueKitError(
            f"{component_id} is opt-in and requires --allow-risky after reviewing its listed limitations."
        )
    if not source_path.is_file():
        raise RescueKitError(f"Import source is not a regular file: {source_path}")
    source_size = source_path.stat().st_size
    if source_size > component["expected_size_bytes"] and not component.get("size_is_estimate", False):
        raise RescueKitError("Import file is larger than the manifest's exact expected size.")
    free = shutil.disk_usage(volume_root).free
    required = max(source_size, component_space_bytes(component))
    reserve = manifest["toolkit"]["reserve_bytes"] if reserve_bytes is None else reserve_bytes
    if free - required < reserve:
        raise RescueKitError(
            f"Not enough free space to import {component_id} while preserving the {reserve}-byte reserve."
        )
    if dry_run:
        LOG.info("Would import %s (%s bytes) from %s", component_id, source_size, source_path)
        LOG.info("Would verify the SHA-256 and any configured publisher signature before publishing.")
        return None

    stage_dir = safe_child(toolkit_root, f".staging/{component_id}-{component['latest_available_version']}")
    _prepare_stage(stage_dir, component_id, component["latest_available_version"])
    staged = stage_dir / "download.part"
    with source_path.open("rb") as input_stream, staged.open("wb") as output_stream:
        shutil.copyfileobj(input_stream, output_stream, CHUNK_SIZE)
        output_stream.flush()
        os.fsync(output_stream.fileno())
    expected_digest, signature_fingerprint = _source_digest(component, source, stage_dir)
    actual_digest = sha256_file(staged)
    if not expected_digest or actual_digest != expected_digest.lower():
        raise RescueKitError(
            f"SHA-256 mismatch for {component_id}: expected {expected_digest}, received {actual_digest}."
        )
    installed = _publish(
        volume_root,
        toolkit_root,
        manifest,
        manifest_path,
        component,
        source,
        staged,
        actual_digest,
        signature_fingerprint,
    )
    _cleanup_successful_stage(stage_dir, component_id, component["latest_available_version"])
    return installed
