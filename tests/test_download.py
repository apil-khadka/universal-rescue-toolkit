from __future__ import annotations

import hashlib
import io
import tempfile
import tarfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from rescuekit.common import RescueKitError, atomic_write_json
from rescuekit.download import (
    _extract_archive,
    _resume_metadata,
    _source_digest,
    download_to_part,
    sha256_file,
)


class FakeResponse(io.BytesIO):
    def __init__(self, payload: bytes, *, status: int, headers: dict[str, str], url: str) -> None:
        super().__init__(payload)
        self.status = status
        self.headers = headers
        self._url = url

    def geturl(self) -> str:
        return self._url

    def getcode(self) -> int:
        return self.status

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


class DownloadTests(unittest.TestCase):
    def test_cleartext_checksum_signature_is_checked_for_manual_imports(self) -> None:
        digest = "a" * 64
        component = {"id": "fedora-workstation"}
        source = {
            "sha256": digest,
            "checksum_url": "https://official.example/Fedora-CHECKSUM",
            "checksum_filename": "Fedora.iso",
            "signature": {
                "url": "https://official.example/Fedora-CHECKSUM",
                "key_url": "https://official.example/fedora.gpg",
                "fingerprint": "1" * 40,
                "target": "checksum",
                "format": "cleartext",
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch(
                    "rescuekit.download.fetch_small",
                    return_value=f"{digest} *Fedora.iso\n".encode(),
                ),
                patch("rescuekit.download._gpg_verify", return_value="1" * 40) as verify,
            ):
                result = _source_digest(component, source, Path(directory))
        self.assertEqual((digest, "1" * 40), result)
        self.assertEqual("cleartext", verify.call_args.args[-1])

    def test_download_streams_to_staging_and_hashes_content(self) -> None:
        payload = b"verified test payload"
        response = FakeResponse(
            payload,
            status=200,
            headers={"Content-Length": str(len(payload)), "ETag": '"test"'},
            url="https://official.example/test.bin",
        )
        with tempfile.TemporaryDirectory() as directory:
            part = Path(directory) / "download.part"
            with patch("rescuekit.download.urllib.request.urlopen", return_value=response):
                path, size = download_to_part(
                    "https://official.example/test.bin",
                    part,
                    max_bytes=1024,
                )
            self.assertEqual(len(payload), size)
            self.assertEqual(payload, path.read_bytes())
            self.assertEqual(hashlib.sha256(payload).hexdigest(), sha256_file(path))

    def test_download_resumes_only_after_valid_range_response(self) -> None:
        url = "https://official.example/test.bin"
        response = FakeResponse(
            b"def",
            status=206,
            headers={"Content-Length": "3", "Content-Range": "bytes 3-5/6"},
            url=url,
        )
        with tempfile.TemporaryDirectory() as directory:
            part = Path(directory) / "download.part"
            part.write_bytes(b"abc")
            atomic_write_json(_resume_metadata(part), {"url": url, "etag": '"old"'})
            with patch("rescuekit.download.urllib.request.urlopen", return_value=response) as opener:
                path, size = download_to_part(url, part, max_bytes=1024)
            self.assertEqual(6, size)
            self.assertEqual(b"abcdef", path.read_bytes())
            request = opener.call_args.args[0]
            self.assertEqual("bytes=3-", request.get_header("Range"))
            self.assertEqual('"old"', request.get_header("If-range"))

    def test_invalid_range_response_is_rejected(self) -> None:
        url = "https://official.example/test.bin"
        response = FakeResponse(
            b"def",
            status=206,
            headers={"Content-Length": "3", "Content-Range": "bytes 0-2/6"},
            url=url,
        )
        with tempfile.TemporaryDirectory() as directory:
            part = Path(directory) / "download.part"
            part.write_bytes(b"abc")
            atomic_write_json(_resume_metadata(part), {"url": url})
            with patch("rescuekit.download.urllib.request.urlopen", return_value=response):
                with self.assertRaises(RescueKitError):
                    download_to_part(url, part, max_bytes=1024)

    def test_http_redirect_is_rejected(self) -> None:
        url = "https://official.example/test.bin"
        response = FakeResponse(
            b"unsafe",
            status=200,
            headers={"Content-Length": "6"},
            url="http://mirror.example/test.bin",
        )
        with tempfile.TemporaryDirectory() as directory:
            part = Path(directory) / "download.part"
            with patch("rescuekit.download.urllib.request.urlopen", return_value=response):
                with self.assertRaisesRegex(RescueKitError, "insecure HTTP redirect"):
                    download_to_part(url, part, max_bytes=1024)
            self.assertFalse(part.exists())

    def test_download_refuses_to_write_through_partial_symlink(self) -> None:
        url = "https://official.example/test.bin"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            protected = root / "protected.bin"
            protected.write_bytes(b"do not overwrite")
            part = root / "download.part"
            try:
                part.symlink_to(protected)
            except OSError:
                self.skipTest("Symlink creation is not permitted on this Windows configuration.")
            with self.assertRaisesRegex(RescueKitError, "staging symlink"):
                download_to_part(url, part, max_bytes=1024)
            self.assertEqual(b"do not overwrite", protected.read_bytes())

    def test_non_resumable_restart_preserves_partial_when_reserve_would_be_breached(self) -> None:
        url = "https://official.example/test.bin"
        response = FakeResponse(
            b"abcdefghij",
            status=200,
            headers={"Content-Length": "10"},
            url=url,
        )
        with tempfile.TemporaryDirectory() as directory:
            part = Path(directory) / "download.part"
            part.write_bytes(b"abc")
            atomic_write_json(_resume_metadata(part), {"url": url})
            disk_usage = type("DiskUsage", (), {"free": 100})()
            with (
                patch("rescuekit.download.urllib.request.urlopen", return_value=response),
                patch("rescuekit.download.shutil.disk_usage", return_value=disk_usage),
            ):
                with self.assertRaisesRegex(RescueKitError, "does not support resuming"):
                    download_to_part(url, part, max_bytes=1024, reserve_bytes=100)
            self.assertEqual(b"abc", part.read_bytes())

    def test_zip_member_extraction_uses_only_the_declared_member(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "source.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("ignored.txt", b"not installed")
                archive.writestr("memtest.iso", b"bootable test payload")
            source = {
                "artifact_type": "zip_member",
                "archive_member": "memtest.iso",
                "output_filename": "memtest86plus.iso",
                "max_extracted_bytes": 1024,
            }
            output = _extract_archive(
                archive_path,
                source,
                {"id": "memtest86plus", "expected_size_bytes": 1024},
                root / "stage",
            )
            self.assertEqual("memtest86plus.iso", output.name)
            self.assertEqual(b"bootable test payload", output.read_bytes())

    def test_archive_path_traversal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "source.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("../escape.txt", b"unsafe")
            source = {
                "artifact_type": "zip_directory",
                "archive_root": "package",
            }
            with self.assertRaises(RescueKitError):
                _extract_archive(
                    archive_path,
                    source,
                    {"id": "test", "expected_size_bytes": 1024},
                    root / "stage",
                )

    def test_directory_archive_without_known_top_level_is_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "source.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("testdisk_win.exe", b"not executed")
                archive.writestr("photorec_win.exe", b"not executed")
            source = {"artifact_type": "zip_directory"}
            extracted = _extract_archive(
                archive_path,
                source,
                {"id": "testdisk", "expected_size_bytes": 1024},
                root / "stage",
            )
            self.assertEqual(b"not executed", (extracted / "photorec_win.exe").read_bytes())

    def test_tar_bz2_archive_extracts_regular_files_safely(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "source.tar.bz2"
            payload = b"portable tool data"
            with tarfile.open(archive_path, "w:bz2") as archive:
                info = tarfile.TarInfo("testdisk/README.txt")
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
            extracted = _extract_archive(
                archive_path,
                {"artifact_type": "tar_bz2_directory"},
                {"id": "testdisk", "expected_size_bytes": 1024},
                root / "stage",
            )
            self.assertEqual(payload, (extracted / "testdisk/README.txt").read_bytes())

    def test_tar_bz2_archive_path_traversal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "source.tar.bz2"
            payload = b"unsafe"
            with tarfile.open(archive_path, "w:bz2") as archive:
                info = tarfile.TarInfo("../escape.txt")
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
            with self.assertRaises(RescueKitError):
                _extract_archive(
                    archive_path,
                    {"artifact_type": "tar_bz2_directory"},
                    {"id": "testdisk", "expected_size_bytes": 1024},
                    root / "stage",
                )


if __name__ == "__main__":
    unittest.main()
