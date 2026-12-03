"""Generate platform icons and dependency notices for PyInstaller builds."""

from __future__ import annotations

import importlib.metadata
import os
import platform
import struct
import sys
import sysconfig
import tomllib
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

QT_LICENSE_URL = "https://doc.qt.io/qt-6/licensing.html"
QT_THIRD_PARTY_URL = "https://doc.qt.io/qt-6/licenses-used-in-qt.html"


def _png_icon(renderer: QSvgRenderer, size: int) -> bytes:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()

    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise RuntimeError("Could not encode the application icon.")
    return bytes(buffer.data())


def _write_icons(project_root: Path, build_directory: Path) -> dict[str, Path]:
    icon_source = (
        project_root
        / "src"
        / "pdf_unlocker"
        / "resources"
        / "icons"
        / "pdf-unlocker.svg"
    )
    renderer = QSvgRenderer(str(icon_source))
    if not renderer.isValid():
        raise RuntimeError("The application SVG icon is invalid.")

    icon_directory = build_directory / "icons"
    icon_directory.mkdir(parents=True, exist_ok=True)

    png = _png_icon(renderer, 256)
    ico = (
        struct.pack("<HHH", 0, 1, 1)
        + struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22)
        + png
    )
    windows_icon = icon_directory / "pdf-unlocker.ico"
    windows_icon.write_bytes(ico)

    icns_chunks = bytearray()
    for size, chunk_type in (
        (128, b"ic07"),
        (256, b"ic08"),
        (512, b"ic09"),
        (1024, b"ic10"),
    ):
        image_data = _png_icon(renderer, size)
        icns_chunks.extend(
            struct.pack(">4sI", chunk_type, len(image_data) + 8) + image_data
        )
    macos_icon = icon_directory / "pdf-unlocker.icns"
    macos_icon.write_bytes(struct.pack(">4sI", b"icns", len(icns_chunks) + 8))
    with macos_icon.open("ab") as icon_file:
        icon_file.write(icns_chunks)

    return {"windows": windows_icon, "macos": macos_icon}


def _runtime_distributions(project_root: Path) -> list[importlib.metadata.Distribution]:
    project_metadata = tomllib.loads((project_root / "pyproject.toml").read_text())
    environment = default_environment()
    environment["extra"] = ""
    distributions: dict[str, importlib.metadata.Distribution] = {}
    pending = [
        Requirement(requirement).name
        for requirement in project_metadata["project"]["dependencies"]
    ]

    while pending:
        name = pending.pop()
        key = name.casefold().replace("_", "-")
        if key in distributions:
            continue
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError as error:
            raise RuntimeError(
                f"Runtime dependency {name!r} is not installed."
            ) from error
        distributions[key] = distribution

        for raw_requirement in distribution.requires or ():
            requirement = Requirement(raw_requirement)
            if requirement.marker and not requirement.marker.evaluate(environment):
                continue
            pending.append(requirement.name)

    return sorted(
        distributions.values(),
        key=lambda distribution: distribution.metadata["Name"].casefold(),
    )


def _dependency_notices(project_root: Path) -> str:
    distributions = _runtime_distributions(project_root)
    sections = [
        "PDF Unlocker — third-party dependency notices",
        "",
        "Generated from the runtime dependency metadata installed for this build.",
        "This file covers third-party components only; it does not select or grant",
        "a license for the PDF Unlocker project.",
        "",
    ]

    python_licenses = (
        Path(sys.base_prefix) / "LICENSE.txt",
        Path(sys.base_prefix) / "LICENSE",
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
    )
    python_license = next((path for path in python_licenses if path.is_file()), None)
    sections.extend((f"## CPython {platform.python_version()}", ""))
    if python_license is None:
        sections.append(
            "Review the license of the CPython runtime used for this build."
        )
    else:
        sections.append(
            python_license.read_text(encoding="utf-8", errors="replace").strip()
        )
    sections.append("")

    for distribution in distributions:
        name = distribution.metadata["Name"]
        license_expression = (
            distribution.metadata.get("License-Expression")
            or distribution.metadata.get("License")
            or "Not specified in package metadata"
        )
        sections.extend(
            (
                f"## {name} {distribution.version}",
                "",
                f"License metadata: {license_expression}",
                "",
            )
        )
        license_files = [
            distribution.locate_file(file)
            for file in distribution.files or ()
            if ".dist-info/licenses/" in str(file).replace("\\", "/").lower()
        ]
        if not license_files:
            sections.extend(
                ("No license text was present in the installed distribution.", "")
            )
            continue

        for license_file in sorted(
            license_files, key=lambda path: str(path).casefold()
        ):
            if not license_file.is_file():
                continue
            if license_file.name == "LicenseRef-Qt-Commercial.txt":
                sections.extend(
                    (
                        "This wheel-provided commercial-license reference is not",
                        "evidence that the project holds a commercial Qt license.",
                        "",
                    )
                )
            sections.extend(
                (
                    f"### {license_file.name}",
                    "",
                    license_file.read_text(encoding="utf-8", errors="replace").strip(),
                    "",
                )
            )

    if any(
        distribution.metadata["Name"].casefold().startswith(("pyside6", "shiboken6"))
        for distribution in distributions
    ):
        sections.extend(
            (
                "## Qt licensing and component notices",
                "",
                "The installed Qt binding metadata and wheel license files do not",
                "establish which licensing option or component notices apply to a",
                "particular final build. Review the Qt license terms and the notices",
                "for the Qt libraries and plugins actually included in the artifact:",
                "",
                QT_LICENSE_URL,
                QT_THIRD_PARTY_URL,
                "",
            )
        )

    if native_notices := os.environ.get("PDF_UNLOCKER_NATIVE_NOTICES"):
        sections.extend((Path(native_notices).read_text(encoding="utf-8").strip(), ""))

    return "\n".join(sections)


def prepare_build_inputs(project_root: Path, build_directory: Path) -> dict[str, Path]:
    """Create build-only icon files and a version-specific dependency notice."""
    build_directory.mkdir(parents=True, exist_ok=True)
    icons = _write_icons(project_root, build_directory)
    notices = build_directory / "THIRD_PARTY_NOTICES.txt"
    notices.write_text(
        _dependency_notices(project_root),
        encoding="utf-8",
        newline="\n",
    )
    return {**icons, "notices": notices}


def write_build_manifest(
    build_directory: Path, binaries: list[tuple[str, str, str]]
) -> None:
    versions = sorted(
        {
            f"{distribution.metadata['Name']}=={distribution.version}"
            for distribution in importlib.metadata.distributions()
        }
    )
    native_files = sorted({name.replace("\\", "/") for name, _, _ in binaries})
    lines = [
        f"Python {platform.python_version()}",
        f"Build host {platform.platform()} ({platform.machine()})",
        "",
        "Installed Python distributions",
        *versions,
        "",
        "Native files collected by PyInstaller",
        *native_files,
        "",
    ]
    (build_directory / "BUILD_MANIFEST.txt").write_text(
        "\n".join(lines), encoding="utf-8", newline="\n"
    )
