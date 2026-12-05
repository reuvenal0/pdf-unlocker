"""Infrastructure tests for the package and application entry points."""

import importlib
import pkgutil
import subprocess
import sys
from pathlib import Path
from typing import cast

import pikepdf
import pytest
from PySide6.QtWidgets import QApplication

import pdf_unlocker
from pdf_unlocker.application import _run_packaging_smoke_test, main


def test_package_metadata_is_available() -> None:
    assert isinstance(pdf_unlocker.__version__, str)
    assert pdf_unlocker.__version__


def test_application_entry_point_creates_and_runs_window(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FakeWindow:
        def __init__(self) -> None:
            self.shown = False

        def show(self) -> None:
            self.shown = True

    monkeypatch.setattr(QApplication, "exec", lambda _self: 23)
    monkeypatch.setattr("pdf_unlocker.ui.main_window.MainWindow", FakeWindow)

    assert main() == 23


def test_packaging_smoke_test_argument_runs_smoke_test(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["pdf-unlocker", "--packaging-smoke-test"])
    monkeypatch.setattr("pdf_unlocker.application._run_packaging_smoke_test", lambda: 0)

    assert main() == 0


def test_packaging_smoke_test_runs_qt_and_pdf_workflow(
    qapp: QApplication, tmp_path: Path
) -> None:
    report = tmp_path / "qpdf-version.txt"
    assert _run_packaging_smoke_test(report) == 0
    assert report.read_text(encoding="utf-8").strip() == pikepdf.__libqpdf_version__


def test_module_entry_point_imports_without_launching_gui(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import pdf_unlocker.__main__; print(pdf_unlocker.__version__)",
        ],
        capture_output=True,
        check=False,
        text=True,
        cwd=tmp_path,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == pdf_unlocker.__version__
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
assert callable(main)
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
