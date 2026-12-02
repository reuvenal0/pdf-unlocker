"""Contract tests for the M1.1 PDF engine interface."""

import inspect
import subprocess
import sys
from pathlib import Path

from pdf_unlocker.core.pdf_engine import unlock_pdf
from pdf_unlocker.models import ProcessingResult


def test_unlock_pdf_has_declared_engine_interface() -> None:
    signature = inspect.signature(unlock_pdf)
    parameters = signature.parameters

    assert tuple(parameters) == ("source", "output_directory", "passwords")
    assert tuple(parameter.annotation for parameter in parameters.values()) == (
        Path,
        Path,
        tuple[str, ...],
    )
    assert all(
        parameter.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
        for parameter in parameters.values()
    )
    assert all(
        parameter.default is inspect.Parameter.empty
        for parameter in parameters.values()
    )
    assert signature.return_annotation is ProcessingResult


def test_engine_import_does_not_require_gui_or_pdf_libraries() -> None:
    import_guard = """
import builtins

real_import = builtins.__import__

def guarded_import(name, *args, **kwargs):
    if name.partition(".")[0] in {"PySide6", "pikepdf"}:
        raise AssertionError(f"Unexpected optional import: {name}")
    return real_import(name, *args, **kwargs)

builtins.__import__ = guarded_import
from pdf_unlocker.core.pdf_engine import unlock_pdf
assert callable(unlock_pdf)
"""
    result = subprocess.run(
        [sys.executable, "-c", import_guard],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0
    assert "Unexpected optional import" not in result.stderr
