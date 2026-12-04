"""Build and smoke-test a native PyInstaller distribution artifact."""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from packaging.version import Version

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SPEC_FILE = PROJECT_ROOT / "packaging" / "pdf_unlocker.spec"
BUILD_MANIFEST = "BUILD_MANIFEST.txt"
# First upstream version intended to contain the reviewed qpdf security fixes.
MINIMUM_PYTHON = (3, 12, 16)
MINIMUM_QPDF = Version("12.4.3")


def _target() -> tuple[str, str]:
    machine = platform.machine().casefold()
    if sys.platform == "win32" and machine in ("amd64", "x86_64"):
        return "windows", "PDF-Unlocker-Windows-x64"
    if sys.platform == "darwin" and machine == "arm64":
        return "macos", "PDF-Unlocker-macOS-arm64"
    if sys.platform == "linux" and machine in ("amd64", "x86_64"):
        return "linux", "PDF-Unlocker-Linux-x64"
    raise RuntimeError(
        f"Unsupported native build target: {sys.platform}/{platform.machine()}."
    )


def _publish(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with source.open("rb") as source_file:
            with destination.open("xb") as target_file:
                created = True
                shutil.copyfileobj(source_file, target_file)
    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise


def _create_macos_archive(
    app_bundle: Path,
    documentation: tuple[Path, ...],
    temporary_directory: Path,
    archive_path: Path,
) -> Path:
    staging = temporary_directory / app_bundle.stem
    staging.mkdir()
    shutil.copytree(app_bundle, staging / app_bundle.name, symlinks=True)
    for document in documentation:
        shutil.copy2(document, staging / document.name)
    staged_archive = temporary_directory / archive_path.name
    subprocess.run(
        [
            "ditto",
            "-c",
            "-k",
            "--sequesterRsrc",
            "--keepParent",
            str(staging),
            str(staged_archive),
        ],
        check=True,
    )
    return staged_archive


def _create_linux_archive(
    app_directory: Path,
    documentation: tuple[Path, ...],
    temporary_directory: Path,
    archive_path: Path,
) -> Path:
    staged_archive = temporary_directory / archive_path.name
    with tarfile.open(staged_archive, "w:gz") as archive:
        archive.add(app_directory, arcname=app_directory.name)
        for document in documentation:
            archive.add(document, arcname=f"{app_directory.name}/{document.name}")
    return staged_archive


def _extract_executable(
    platform_name: str, application_name: str, archive: Path, extract_directory: Path
) -> Path:
    if platform_name == "windows":
        return archive
    if platform_name == "macos":
        subprocess.run(
            ["ditto", "-x", "-k", str(archive), str(extract_directory)], check=True
        )
        return (
            extract_directory
            / application_name
            / f"{application_name}.app"
            / "Contents"
            / "MacOS"
            / application_name
        )
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(extract_directory, filter="data")
    return extract_directory / application_name / application_name


def _smoke_test(executable: Path, report: Path, *, native: bool) -> str:
    environment = os.environ.copy()
    if native:
        environment.pop("QT_QPA_PLATFORM", None)
    else:
        environment["QT_QPA_PLATFORM"] = "offscreen"
    subprocess.run(
        [str(executable), "--packaging-smoke-test", str(report)],
        cwd=executable.parent,
        env=environment,
        check=True,
        timeout=180,
    )
    bundled = report.read_text(encoding="utf-8").strip()
    if (
        not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", bundled)
        or Version(bundled) < MINIMUM_QPDF
    ):
        raise RuntimeError(
            f"Packaged application reported qpdf {bundled[:64]!r}. "
            f"Release packaging requires a stable qpdf >= {MINIMUM_QPDF}."
        )
    return bundled


def build(output_directory: Path, *, native_smoke: bool = False) -> list[Path]:
    """Build, launch-smoke-test, then publish native artifacts without overwrite."""
    platform_name, application_name = _target()
    if platform_name == "windows":
        artifact_name = f"{application_name}.exe"
        final_names = (
            artifact_name,
            "THIRD_PARTY_NOTICES.txt",
            "LICENSE",
            BUILD_MANIFEST,
        )
    elif platform_name == "macos":
        artifact_name = f"{application_name}.zip"
        final_names = (artifact_name,)
    else:
        artifact_name = f"{application_name}.tar.gz"
        final_names = (artifact_name,)

    destinations = [output_directory / name for name in final_names]
    existing = [path for path in destinations if path.exists() or path.is_symlink()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing build output: "
            + ", ".join(str(path) for path in existing)
        )

    output_directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pdf-unlocker-build-") as directory:
        temporary_directory = Path(directory)
        temporary_dist = temporary_directory / "dist"
        build_directory = temporary_directory / "generated"
        environment = os.environ.copy()
        environment["PDF_UNLOCKER_BUILD_DIR"] = str(build_directory)

        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--clean",
                "--noconfirm",
                "--distpath",
                str(temporary_dist),
                "--workpath",
                str(temporary_directory / "work"),
                str(SPEC_FILE),
            ],
            cwd=PROJECT_ROOT,
            env=environment,
            check=True,
        )

        documentation = (
            build_directory / "THIRD_PARTY_NOTICES.txt",
            PROJECT_ROOT / "LICENSE",
            build_directory / BUILD_MANIFEST,
        )
        if platform_name == "windows":
            artifact = temporary_dist / artifact_name
            staged_artifacts = [artifact, *documentation]
        elif platform_name == "macos":
            artifact = _create_macos_archive(
                temporary_dist / f"{application_name}.app",
                documentation,
                temporary_directory,
                temporary_directory / artifact_name,
            )
            staged_artifacts = [artifact]
        else:
            artifact = _create_linux_archive(
                temporary_dist / application_name,
                documentation,
                temporary_directory,
                temporary_directory / artifact_name,
            )
            staged_artifacts = [artifact]

        executable = _extract_executable(
            platform_name, application_name, artifact, temporary_directory / "extracted"
        )
        bundled_qpdf = _smoke_test(
            executable, temporary_directory / "qpdf-version.txt", native=native_smoke
        )
        print(f"Packaged application loaded qpdf {bundled_qpdf}.", flush=True)

        if sys.version_info[:3] < MINIMUM_PYTHON:
            minimum = ".".join(str(part) for part in MINIMUM_PYTHON)
            raise RuntimeError(f"Release packaging requires Python >= {minimum}.")

        published: list[Path] = []
        try:
            for source, destination in zip(staged_artifacts, destinations, strict=True):
                _publish(source, destination)
                published.append(destination)
        except Exception:
            for path in published:
                path.unlink(missing_ok=True)
            raise

    return destinations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "dist",
        help="Directory for the build artifact (default: repository dist directory).",
    )
    parser.add_argument(
        "--native-smoke",
        action="store_true",
        help="Use the native Qt display backend for the packaged smoke test.",
    )
    arguments = parser.parse_args()
    artifacts = build(
        arguments.output_dir.resolve(), native_smoke=arguments.native_smoke
    )
    for artifact in artifacts:
        print(artifact)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
