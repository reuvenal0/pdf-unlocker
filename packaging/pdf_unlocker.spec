# -*- mode: python ; coding: utf-8 -*-

import os
import platform
import runpy
import sys
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

spec_location = Path(SPECPATH).resolve()
packaging_directory = (
    spec_location if spec_location.is_dir() else spec_location.parent
)
project_root = packaging_directory.parent
project_version = tomllib.loads(
    (project_root / "pyproject.toml").read_text(encoding="utf-8")
)["project"]["version"]
build_directory = Path(
    os.environ.get(
        "PDF_UNLOCKER_BUILD_DIR",
        str(project_root / "build" / "packaging"),
    )
)
build_support = runpy.run_path(str(packaging_directory / "build_support.py"))
build_inputs = build_support["prepare_build_inputs"](project_root, build_directory)

pdf_datas = collect_data_files("pikepdf")
application_datas = collect_data_files(
    "pdf_unlocker",
    includes=["resources/**/*"],
)
datas = (
    pdf_datas
    + application_datas
    + [
        (
            str(build_inputs["notices"]),
            "pdf_unlocker/resources/notices",
        )
    ]
)
binaries = []
hiddenimports = []

target_arch = os.environ.get("PDF_UNLOCKER_TARGET_ARCH")
if sys.platform == "win32":
    if platform.machine().casefold() not in ("amd64", "x86_64"):
        raise RuntimeError("The Windows packaging target must be x64.")
    app_name = "PDF-Unlocker-Windows-x64"
    app_icon = str(build_inputs["windows"])
elif sys.platform == "darwin":
    host_arch = platform.machine().casefold()
    target_arch = target_arch or host_arch
    if target_arch not in ("arm64", "x86_64") or target_arch != host_arch:
        raise RuntimeError(
            "Build macOS artifacts natively on the matching arm64 or x86_64 host."
        )
    arch_label = "arm64" if target_arch == "arm64" else "x64"
    app_name = f"PDF-Unlocker-macOS-{arch_label}"
    app_icon = str(build_inputs["macos"])
elif sys.platform == "linux":
    if platform.machine().casefold() not in ("amd64", "x86_64"):
        raise RuntimeError("The Linux packaging target must be x64.")
    app_name = "PDF-Unlocker-Linux-x64"
    app_icon = None
else:
    raise RuntimeError(f"Unsupported packaging host: {sys.platform}")

a = Analysis(
    [str(project_root / "src" / "pdf_unlocker" / "__main__.py")],
    pathex=[str(project_root / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
build_support["write_build_manifest"](build_directory, a.binaries)
pyz = PYZ(a.pure)

if sys.platform == "win32":
    app = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name=app_name,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=app_icon,
    )
else:
    app = EXE(
        pyz,
        a.scripts,
        [],
        [],
        name=app_name,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=target_arch if sys.platform == "darwin" else None,
        codesign_identity=None,
        entitlements_file=None,
        exclude_binaries=True,
        icon=None,
    )
    collected = COLLECT(
        app,
        a.binaries,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name=app_name,
    )
    if sys.platform == "darwin":
        bundle = BUNDLE(
            collected,
            name=f"{app_name}.app",
            icon=app_icon,
            bundle_identifier="org.pdfunlocker.desktop",
            info_plist={
                "CFBundleDisplayName": "PDF Unlocker",
                "CFBundleShortVersionString": project_version,
                "NSHighResolutionCapable": True,
            },
            target_arch=target_arch,
        )
