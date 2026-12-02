"""Infrastructure tests for the package and application entry points."""

import importlib
import pkgutil
import subprocess
import sys
from pathlib import Path
from typing import cast

import pdf_unlocker
from pdf_unlocker.application import main


def test_package_metadata_is_available() -> None:
    assert isinstance(pdf_unlocker.__version__, str)
    assert pdf_unlocker.__version__


def test_application_entry_point_is_non_interactive(capsys) -> None:
    assert main() == 0
    assert capsys.readouterr().out == (
        f"PDF Unlocker {pdf_unlocker.__version__} (infrastructure milestone)\n"
    )


def test_module_entry_point_runs_without_pythonpath(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pdf_unlocker"],
        capture_output=True,
        check=False,
        text=True,
        cwd=tmp_path,
    )

    assert result.returncode == 0
    assert result.stdout == (
        f"PDF Unlocker {pdf_unlocker.__version__} (infrastructure milestone)\n"
    )
    assert result.stderr == ""


def test_package_import_does_not_require_gui_or_pdf_libraries() -> None:
    import_guard = """
import builtins

real_import = builtins.__import__

def guarded_import(name, *args, **kwargs):
    if name.partition(".")[0] in {"PySide6", "pikepdf"}:
        raise AssertionError(f"Unexpected optional import: {name}")
    return real_import(name, *args, **kwargs)

builtins.__import__ = guarded_import
import pdf_unlocker
from pdf_unlocker.application import main
assert isinstance(pdf_unlocker.__version__, str)
assert main() == 0
"""
    result = subprocess.run(
        [sys.executable, "-c", import_guard],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0
    assert "Unexpected optional import" not in result.stderr


def test_all_package_modules_are_importable() -> None:
    package_path = cast(Path, pdf_unlocker.__path__[0])
    modules = pkgutil.walk_packages([str(package_path)], "pdf_unlocker.")

    for module in modules:
        importlib.import_module(module.name)
