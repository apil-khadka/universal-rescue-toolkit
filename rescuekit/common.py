from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any


class RescueKitError(Exception):
    """Expected, actionable error shown to the CLI user."""


def atomic_write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def atomic_write_json(path: Path, value: Any) -> None:
    encoded = (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    atomic_write_bytes(path, encoded)


def safe_child(root: Path, relative: str | Path) -> Path:
    """Resolve a manifest path and reject traversal or symlink escapes."""
    root_resolved = root.resolve()
    relative_path = Path(relative)
    if relative_path.is_absolute() or any(part in {"..", ""} for part in relative_path.parts):
        raise RescueKitError(f"Unsafe relative path: {relative}")
    candidate = root_resolved
    for part in relative_path.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise RescueKitError(f"Refusing to follow a symlink in a managed path: {candidate}")
    candidate = candidate.resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise RescueKitError(f"Unsafe path outside managed root: {relative}") from exc
    return candidate


def require_https(url: str, *, field: str = "URL") -> None:
    from urllib.parse import urlparse

    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise RescueKitError(f"{field} must be an HTTPS URL without embedded credentials: {url}")


def parse_sha256(text: str, filename: str | None = None) -> str:
    """Parse common SHA-256 sidecar formats and optionally select a matching file."""
    candidates: list[tuple[str, str | None]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.match(r"^([0-9a-fA-F]{64})\s+[* ]?(.+?)\s*$", line)
        if match:
            candidates.append((match.group(1).lower(), match.group(2).replace("\\", "/")))
            continue
        match = re.match(r"^SHA256\s*\((.+)\)\s*=\s*([0-9a-fA-F]{64})$", line, re.IGNORECASE)
        if match:
            candidates.append((match.group(2).lower(), match.group(1).replace("\\", "/")))
            continue
        match = re.match(r"^([0-9a-fA-F]{64})$", line)
        if match:
            candidates.append((match.group(1).lower(), None))

    if not candidates:
        raise RescueKitError("The checksum file did not contain a SHA-256 value.")
    if filename:
        wanted = Path(filename.replace("\\", "/")).name
        matched = [
            digest
            for digest, entry_name in candidates
            if entry_name is None or Path(entry_name).name == wanted
        ]
        if len(matched) == 1:
            return matched[0]
        if not matched:
            raise RescueKitError(f"No SHA-256 checksum entry matched {wanted}.")
        if len(set(matched)) == 1:
            return matched[0]
        raise RescueKitError(f"Multiple SHA-256 checksum entries matched {wanted}.")
    if len(candidates) == 1:
        return candidates[0][0]
    unique = {digest for digest, _ in candidates}
    if len(unique) == 1:
        return unique.pop()
    raise RescueKitError("The checksum file has multiple entries; a filename is required.")


def format_bytes(value: int) -> str:
    gb = value / 1_000_000_000
    return f"{gb:.2f} GB"


def version_key(value: str) -> tuple[tuple[int, int | str], ...]:
    """Create a loose ordering key for dotted numeric and suffixed release strings."""
    parts = re.findall(r"\d+|[A-Za-z]+", value)
    key: list[tuple[int, int | str]] = []
    for part in parts:
        if part.isdigit():
            key.append((1, int(part)))
        else:
            key.append((0, part.lower()))
    return tuple(key)
