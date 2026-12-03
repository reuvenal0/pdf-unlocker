"""Tests for the M1.1 file-processing domain models."""

import subprocess
import sys
from dataclasses import FrozenInstanceError, fields
from pathlib import Path

import pytest

from pdf_unlocker.models import BatchSummary, FileStatus, ProcessingResult


def test_file_status_values_and_names() -> None:
    assert {status.name for status in FileStatus} == {
        "PENDING",
        "PROCESSING",
        "UNLOCKED",
        "WRONG_PASSWORD",
        "ALREADY_UNLOCKED",
        "OUTPUT_EXISTS",
        "NAME_COLLISION",
        "INVALID_PDF",
        "IO_ERROR",
        "UNSUPPORTED_ENCRYPTION",
        "VERIFICATION_FAILED",
        "CANCELLED",
        "UNEXPECTED_ERROR",
    }
    assert {status.value for status in FileStatus} == {
        "pending",
        "processing",
        "unlocked",
        "wrong_password",
        "already_unlocked",
        "output_exists",
        "name_collision",
        "invalid_pdf",
        "io_error",
        "unsupported_encryption",
        "verification_failed",
        "cancelled",
        "unexpected_error",
    }


def test_invalid_file_status_value_is_rejected() -> None:
    with pytest.raises(ValueError):
        FileStatus("not_a_status")


def test_processing_result_construction_with_destination(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    destination = tmp_path / "unlocked.pdf"

    result = ProcessingResult(
        source=source,
        destination=destination,
        status=FileStatus.UNLOCKED,
        attempts=2,
        error=None,
    )

    assert result.source == source
    assert result.destination == destination
    assert result.status is FileStatus.UNLOCKED
    assert result.attempts == 2
    assert result.error is None


def test_processing_result_can_omit_destination_for_failure(tmp_path: Path) -> None:
    result = ProcessingResult(
        source=tmp_path / "source.pdf",
        destination=None,
        status=FileStatus.INVALID_PDF,
        error="safe error text",
    )

    assert result.destination is None
    assert result.error == "safe error text"


def test_unlocked_result_requires_destination(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="destination"):
        ProcessingResult(
            source=tmp_path / "source.pdf",
            destination=None,
            status=FileStatus.UNLOCKED,
        )


def test_processing_result_attempts_default_to_zero(tmp_path: Path) -> None:
    result = ProcessingResult(
        source=tmp_path / "source.pdf",
        destination=None,
        status=FileStatus.PENDING,
    )

    assert result.attempts == 0


def test_processing_result_rejects_negative_attempt_count(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="attempts"):
        ProcessingResult(
            source=tmp_path / "source.pdf",
            destination=None,
            status=FileStatus.WRONG_PASSWORD,
            attempts=-1,
        )


def test_processing_result_is_frozen_and_slotted(tmp_path: Path) -> None:
    result = ProcessingResult(
        source=tmp_path / "source.pdf",
        destination=None,
        status=FileStatus.PENDING,
    )

    with pytest.raises(FrozenInstanceError):
        result.status = FileStatus.PROCESSING

    assert not hasattr(result, "__dict__")
    assert hasattr(type(result), "__slots__")


def test_processing_result_exposes_no_password_field(tmp_path: Path) -> None:
    result = ProcessingResult(
        source=tmp_path / "source.pdf",
        destination=None,
        status=FileStatus.WRONG_PASSWORD,
        attempts=3,
        error="Authentication failed.",
    )

    assert [field.name for field in fields(result)] == [
        "source",
        "destination",
        "status",
        "attempts",
        "error",
        "warning",
    ]
    assert "password" not in {field.name.lower() for field in fields(result)}


def test_processing_result_repr_omits_error_text(tmp_path: Path) -> None:
    sensitive_error_text = "password-bearing exception text"
    result = ProcessingResult(
        source=tmp_path / "source.pdf",
        destination=None,
        status=FileStatus.WRONG_PASSWORD,
        error=sensitive_error_text,
    )

    assert result.error == sensitive_error_text
    assert sensitive_error_text not in repr(result)


def test_batch_summary_counts_terminal_results(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    results = (
        ProcessingResult(source, tmp_path / "unlocked.pdf", FileStatus.UNLOCKED),
        ProcessingResult(source, None, FileStatus.ALREADY_UNLOCKED),
        ProcessingResult(source, None, FileStatus.CANCELLED),
        ProcessingResult(source, None, FileStatus.IO_ERROR),
    )

    summary = BatchSummary(results)

    assert summary.total == 4
    assert summary.unlocked == 1
    assert summary.already_unlocked == 1
    assert summary.cancelled == 1
    assert summary.failed == 1


def test_batch_summary_rejects_nonterminal_results(tmp_path: Path) -> None:
    pending = ProcessingResult(
        tmp_path / "source.pdf",
        None,
        FileStatus.PENDING,
    )

    with pytest.raises(ValueError, match="terminal"):
        BatchSummary((pending,))


def test_batch_summary_copies_mutable_results_to_an_immutable_tuple(
    tmp_path: Path,
) -> None:
    result = ProcessingResult(
        tmp_path / "source.pdf",
        None,
        FileStatus.ALREADY_UNLOCKED,
    )
    results = [result]

    summary = BatchSummary(results)
    results.clear()

    assert summary.results == (result,)
    assert isinstance(summary.results, tuple)


def test_domain_models_import_without_qt_or_pdf_libraries() -> None:
    import_guard = """
import builtins

real_import = builtins.__import__

def guarded_import(name, *args, **kwargs):
    if name.partition(".")[0] in {"PySide6", "pikepdf"}:
        raise AssertionError(f"Unexpected optional import: {name}")
    return real_import(name, *args, **kwargs)

builtins.__import__ = guarded_import
from pdf_unlocker.models import FileStatus, ProcessingResult
assert len(tuple(FileStatus)) > 0
assert hasattr(ProcessingResult, "__dataclass_fields__")
"""
    result = subprocess.run(
        [sys.executable, "-c", import_guard],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0
    assert "Unexpected optional import" not in result.stderr
