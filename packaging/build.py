"""Build and smoke-test a native PyInstaller distribution artifact."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SPEC_FILE = PROJECT_ROOT / "packaging" / "pdf_unlocker.spec"


def _target() -> tuple[str, str, str]:
    machine = platform.machine().casefold()
    if sys.platform == "win32" and machine in ("amd64", "x86_64"):
        return "windows", "x64", "PDF-Unlocker-Windows-x64"
    if sys.platform == "darwin" and machine in ("arm64", "x86_64"):
        arch = "arm64" if machine == "arm64" else "x64"
        return "macos", arch, f"PDF-Unlocker-macOS-{arch}"
    if sys.platform == "linux" and machine in ("amd64", "x86_64"):
        return "linux", "x64", "PDF-Unlocker-Linux-x64"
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
    notices: Path,
    license_file: Path,
    temporary_directory: Path,
    archive_path: Path,
) -> Path:
    staging = temporary_directory / app_bundle.stem
    staging.mkdir()
    shutil.copytree(app_bundle, staging / app_bundle.name, symlinks=True)
    shutil.copy2(notices, staging / "THIRD_PARTY_NOTICES.txt")
    shutil.copy2(license_file, staging / "LICENSE")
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
    notices: Path,
    license_file: Path,
    temporary_directory: Path,
    archive_path: Path,
) -> Path:
    staged_archive = temporary_directory / archive_path.name
    with tarfile.open(staged_archive, "w:gz") as archive:
        archive.add(app_directory, arcname=app_directory.name)
        archive.add(
            notices,
            arcname=f"{app_directory.name}/THIRD_PARTY_NOTICES.txt",
        )
        archive.add(license_file, arcname=f"{app_directory.name}/LICENSE")
    return staged_archive


def build(output_directory: Path) -> list[Path]:
    """Build, launch-smoke-test, then publish native artifacts without overwrite."""
    platform_name, architecture, application_name = _target()
    if platform_name == "windows":
        artifact_name = f"{application_name}.exe"
        final_names = (artifact_name, "THIRD_PARTY_NOTICES.txt", "LICENSE")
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
        environment["PDF_UNLOCKER_TARGET_ARCH"] = (
            "arm64" if architecture == "arm64" else "x86_64"
        )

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

        notices = build_directory / "THIRD_PARTY_NOTICES.txt"
        license_file = PROJECT_ROOT / "LICENSE"
        if platform_name == "windows":
            app_path = temporary_dist / f"{application_name}.exe"
        elif platform_name == "macos":
            app_path = temporary_dist / f"{application_name}.app"
            app_path = app_path / "Contents" / "MacOS" / application_name
        else:
            app_path = temporary_dist / application_name / application_name

        smoke_environment = environment.copy()
        smoke_environment["QT_QPA_PLATFORM"] = "offscreen"
        subprocess.run(
            [str(app_path), "--packaging-smoke-test"],
            cwd=temporary_directory,
            env=smoke_environment,
            check=True,
            timeout=180,
        )

        if platform_name == "windows":
            staged_artifacts = [
                temporary_dist / f"{application_name}.exe",
                notices,
                license_file,
            ]
        elif platform_name == "macos":
            staged_artifacts = [
                _create_macos_archive(
                    temporary_dist / f"{application_name}.app",
                    notices,
                    license_file,
                    temporary_directory,
                    temporary_directory / artifact_name,
                )
            ]
        else:
            staged_artifacts = [
                _create_linux_archive(
                    temporary_dist / application_name,
                    notices,
                    license_file,
                    temporary_directory,
                    temporary_directory / artifact_name,
                )
            ]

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
    arguments = parser.parse_args()
    artifacts = build(arguments.output_dir.resolve())
    for artifact in artifacts:
        print(artifact)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
