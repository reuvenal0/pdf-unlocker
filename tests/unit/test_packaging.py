"""Tests for safe local publication of generated packaging artifacts."""

import runpy
import struct
import tarfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUILD_FUNCTIONS = runpy.run_path(str(PROJECT_ROOT / "packaging" / "build.py"))
BUILD_SUPPORT = runpy.run_path(str(PROJECT_ROOT / "packaging" / "build_support.py"))


def test_publish_refuses_to_replace_an_existing_artifact(tmp_path: Path) -> None:
    source = tmp_path / "new.exe"
    destination = tmp_path / "existing.exe"
    source.write_bytes(b"new build")
    destination.write_bytes(b"existing build")

    with pytest.raises(FileExistsError):
        BUILD_FUNCTIONS["_publish"](source, destination)

    assert destination.read_bytes() == b"existing build"


def test_generated_icon_files_have_valid_container_headers(tmp_path: Path) -> None:
    icons = BUILD_SUPPORT["_write_icons"](PROJECT_ROOT, tmp_path)
    ico_bytes = icons["windows"].read_bytes()
    icns_bytes = icons["macos"].read_bytes()

    assert struct.unpack_from("<HHH", ico_bytes) == (0, 1, 1)
    assert icns_bytes[:4] == b"icns"
    assert struct.unpack_from(">I", icns_bytes, 4)[0] == len(icns_bytes)


def test_linux_archive_contains_the_app_and_dependency_notices(
    tmp_path: Path,
) -> None:
    app_directory = tmp_path / "PDF-Unlocker-Linux-x64"
    app_directory.mkdir()
    (app_directory / "PDF-Unlocker-Linux-x64").write_bytes(b"standalone app")
    notices = tmp_path / "THIRD_PARTY_NOTICES.txt"
    notices.write_text("Third-party licenses", encoding="utf-8")
    license_file = tmp_path / "LICENSE"
    license_file.write_text("MIT License", encoding="utf-8")
    manifest = tmp_path / "BUILD_MANIFEST.txt"
    manifest.write_text("Build manifest", encoding="utf-8")
    archive_path = tmp_path / "staged.tar.gz"

    result = BUILD_FUNCTIONS["_create_linux_archive"](
        app_directory,
        (notices, license_file, manifest),
        tmp_path,
        archive_path,
    )

    assert result == archive_path
    with tarfile.open(result, "r:gz") as archive:
        assert (
            archive.extractfile("PDF-Unlocker-Linux-x64/PDF-Unlocker-Linux-x64").read()
            == b"standalone app"
        )
        assert (
            archive.extractfile("PDF-Unlocker-Linux-x64/THIRD_PARTY_NOTICES.txt").read()
            == b"Third-party licenses"
        )
        assert (
            archive.extractfile("PDF-Unlocker-Linux-x64/LICENSE").read()
            == b"MIT License"
        )
    executable = BUILD_FUNCTIONS["_extract_executable"](
        "linux", app_directory.name, result, tmp_path / "extracted"
    )
    assert executable.read_bytes() == b"standalone app"
    assert (executable.parent / manifest.name).read_text() == "Build manifest"


def test_build_manifest_includes_versions_and_native_paths(tmp_path: Path) -> None:
    BUILD_SUPPORT["write_build_manifest"](
        tmp_path, [("PySide6/Qt/plugins/platforms/qwindows.dll", "local.dll", "BINARY")]
    )
    manifest = (tmp_path / "BUILD_MANIFEST.txt").read_text(encoding="utf-8")
    assert "pikepdf==" in manifest
    assert "pyinstaller==" in manifest.lower()
    assert "PySide6/Qt/plugins/platforms/qwindows.dll" in manifest
    assert "local.dll" not in manifest


def test_dependency_notice_includes_source_built_native_components(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    native_notices = tmp_path / "native.txt"
    native_notices.write_text("## qpdf (built from source)\n", encoding="utf-8")
    monkeypatch.setenv("PDF_UNLOCKER_NATIVE_NOTICES", str(native_notices))

    notices = BUILD_SUPPORT["_dependency_notices"](PROJECT_ROOT)

    assert "## qpdf (built from source)" in notices
