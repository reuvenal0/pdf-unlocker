"""Tests for safe local publication of generated packaging artifacts."""

import runpy
import struct
import subprocess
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


@pytest.mark.parametrize(
    ("version", "accepted"),
    [
        ("12.4.2", False),
        ("12.4.3rc1", False),
        ("1!12.4.3", False),
        ("12.4.3+local", False),
        ("12.4.3", True),
    ],
)
def test_package_gate_checks_qpdf_loaded_by_the_executable(
    tmp_path, monkeypatch, version, accepted
):
    executable = tmp_path / "bundled-app"
    report = tmp_path / "loaded-version.txt"

    def record_runtime(command, **_kwargs):
        assert command == [str(executable), "--packaging-smoke-test", str(report)]
        report.write_text(version, encoding="utf-8")

    monkeypatch.setattr(subprocess, "run", record_runtime)
    smoke = BUILD_FUNCTIONS["_smoke_test"]
    if accepted:
        assert smoke(executable, report, native=True) == version
    else:
        with pytest.raises(RuntimeError, match="Release packaging requires"):
            smoke(executable, report, native=True)


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("win32", "AMD64", "PDF-Unlocker-Windows-x64"),
        ("darwin", "arm64", "PDF-Unlocker-macOS-arm64"),
        ("linux", "x86_64", "PDF-Unlocker-Linux-x64"),
        ("darwin", "x86_64", None),
    ],
)
def test_native_package_targets(monkeypatch, system, machine, expected):
    import platform
    import sys

    target = BUILD_FUNCTIONS["_target"]
    monkeypatch.setattr(platform, "machine", lambda: machine)
    with monkeypatch.context() as patch:
        patch.setattr(sys, "platform", system)
        if expected is None:
            with pytest.raises(RuntimeError, match="Unsupported native build target"):
                target()
        else:
            assert target()[1] == expected
