"""Tests for sequential batch processing and cooperative cancellation."""

import subprocess
import sys
from pathlib import Path

import pytest

from pdf_unlocker.core import batch_processor
from pdf_unlocker.models import BatchSummary, FileStatus, ProcessingResult


def test_batch_allocates_deterministic_names_without_overwriting_existing_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_directory = tmp_path / "first"
    second_directory = tmp_path / "second"
    output_directory = tmp_path / "output"
    first_directory.mkdir()
    second_directory.mkdir()
    output_directory.mkdir()
    first_source = first_directory / "report.pdf"
    second_source = second_directory / "report.pdf"
    first_source.write_bytes(b"first")
    second_source.write_bytes(b"second")
    existing = output_directory / "report.PDF"
    existing.write_bytes(b"existing")
    calls: list[tuple[Path, Path]] = []

    def fake_unlock(
        source: Path,
        _output_directory: Path,
        _passwords: tuple[str, ...],
        *,
        destination: Path | None = None,
        expected_source=None,
    ) -> ProcessingResult:
        assert destination is not None
        calls.append((source, destination))
        return ProcessingResult(source, destination, FileStatus.UNLOCKED)

    monkeypatch.setattr(batch_processor, "unlock_pdf", fake_unlock)

    summary = batch_processor.process_batch(
        (first_directory, second_directory),
        output_directory,
        ("pass phrase",),
    )

    assert calls == [
        (first_source, output_directory / "report (2).pdf"),
        (second_source, output_directory / "report (3).pdf"),
    ]
    assert [result.destination for result in summary.results] == [
        output_directory / "report (2).pdf",
        output_directory / "report (3).pdf",
    ]
    assert existing.read_bytes() == b"existing"
    assert summary.total == 2
    assert summary.unlocked == 2


def test_batch_isolates_per_file_failures_and_reports_ordered_progress(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sources = tuple(tmp_path / f"{index}.pdf" for index in range(3))
    for source in sources:
        source.write_bytes(b"pdf")
    calls: list[Path] = []
    progress: list[tuple[int, int, Path, FileStatus]] = []
    started: list[Path] = []
    batch_sizes: list[int] = []

    def fake_unlock(
        source: Path,
        output_directory: Path,
        _passwords: tuple[str, ...],
        *,
        destination: Path | None = None,
        expected_source=None,
    ) -> ProcessingResult:
        calls.append(source)
        if source == sources[1]:
            return ProcessingResult(source, None, FileStatus.IO_ERROR)
        assert destination is not None
        return ProcessingResult(source, destination, FileStatus.UNLOCKED)

    def on_progress(
        completed: int,
        total: int,
        result: ProcessingResult,
    ) -> None:
        progress.append((completed, total, result.source, result.status))

    def on_file_started(source: Path) -> None:
        started.append(source)

    monkeypatch.setattr(batch_processor, "unlock_pdf", fake_unlock)

    summary = batch_processor.process_batch(
        sources,
        tmp_path / "output",
        ("  exact password  ",),
        batch_started_callback=batch_sizes.append,
        file_started_callback=on_file_started,
        progress_callback=on_progress,
    )

    assert calls == list(sources)
    assert started == list(sources)
    assert batch_sizes == [3]
    assert progress == [
        (1, 3, sources[0], FileStatus.UNLOCKED),
        (2, 3, sources[1], FileStatus.IO_ERROR),
        (3, 3, sources[2], FileStatus.UNLOCKED),
    ]
    assert isinstance(summary, BatchSummary)
    assert summary.failed == 1
    assert summary.unlocked == 2


def test_unexpected_engine_error_is_safe_and_does_not_abort_batch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sources = (tmp_path / "first.pdf", tmp_path / "second.pdf")
    for source in sources:
        source.write_bytes(b"pdf")
    calls: list[Path] = []

    def fail_first(
        source: Path,
        output_directory: Path,
        _passwords: tuple[str, ...],
        *,
        destination: Path | None = None,
        expected_source=None,
    ) -> ProcessingResult:
        calls.append(source)
        if source == sources[0]:
            raise RuntimeError("sensitive exception details")
        assert destination is not None
        return ProcessingResult(source, destination, FileStatus.UNLOCKED)

    monkeypatch.setattr(batch_processor, "unlock_pdf", fail_first)

    summary = batch_processor.process_batch(
        sources,
        tmp_path / "output",
        (),
    )

    assert calls == list(sources)
    assert [result.status for result in summary.results] == [
        FileStatus.UNEXPECTED_ERROR,
        FileStatus.UNLOCKED,
    ]
    assert summary.failed == 1
    assert summary.unlocked == 1
    assert "sensitive exception details" not in repr(summary)
    assert summary.results[0].error == "An unexpected processing error occurred."


def test_batch_avoids_source_destination_alias_when_output_is_source_folder(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"original")
    calls: list[Path] = []

    def fake_unlock(
        selected_source: Path,
        output_directory: Path,
        _passwords: tuple[str, ...],
        *,
        destination: Path | None = None,
        expected_source=None,
    ) -> ProcessingResult:
        assert destination is not None
        calls.append(destination)
        assert output_directory == tmp_path
        return ProcessingResult(
            selected_source,
            destination,
            FileStatus.UNLOCKED,
        )

    monkeypatch.setattr(batch_processor, "unlock_pdf", fake_unlock)

    summary = batch_processor.process_batch((source,), tmp_path, ())

    assert calls == [tmp_path / "source (2).pdf"]
    assert summary.unlocked == 1
    assert source.read_bytes() == b"original"


def test_batch_isolates_a_destination_race_and_continues(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_directory = tmp_path / "first"
    second_directory = tmp_path / "second"
    output_directory = tmp_path / "output"
    first_directory.mkdir()
    second_directory.mkdir()
    output_directory.mkdir()
    first = first_directory / "same.pdf"
    second = second_directory / "same.pdf"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    calls: list[Path] = []

    def fake_unlock(
        source: Path,
        _output_directory: Path,
        _passwords: tuple[str, ...],
        *,
        destination: Path | None = None,
        expected_source=None,
    ) -> ProcessingResult:
        assert destination is not None
        calls.append(destination)
        if source == first:
            destination.write_bytes(b"concurrent output")
            return ProcessingResult(source, None, FileStatus.OUTPUT_EXISTS)
        return ProcessingResult(source, destination, FileStatus.UNLOCKED)

    monkeypatch.setattr(batch_processor, "unlock_pdf", fake_unlock)

    summary = batch_processor.process_batch(
        (first_directory, second_directory),
        output_directory,
        (),
    )

    assert calls == [
        output_directory / "same.pdf",
        output_directory / "same (2).pdf",
    ]
    assert [result.status for result in summary.results] == [
        FileStatus.OUTPUT_EXISTS,
        FileStatus.UNLOCKED,
    ]
    assert (output_directory / "same.pdf").read_bytes() == b"concurrent output"


@pytest.mark.parametrize(
    ("error_type", "message"),
    [
        (PermissionError, "Access to the output folder was denied."),
        (OSError, "Unable to prepare the output location."),
    ],
)
def test_output_directory_scan_failure_is_reported_for_each_pdf(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    error_type: type[OSError],
    message: str,
) -> None:
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    sources = (tmp_path / "one.pdf", tmp_path / "two.pdf")
    for source in sources:
        source.write_bytes(b"pdf")
    original_iterdir = Path.iterdir

    def fail_output_scan(path: Path):
        if path == output_directory:
            raise error_type("private output path")
        return original_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", fail_output_scan)
    monkeypatch.setattr(
        batch_processor,
        "unlock_pdf",
        lambda *_args, **_kwargs: pytest.fail("Engine ran with inaccessible output"),
    )

    summary = batch_processor.process_batch(sources, output_directory, ())

    assert [result.status for result in summary.results] == [
        FileStatus.IO_ERROR,
        FileStatus.IO_ERROR,
    ]
    for result in summary.results:
        assert result.error is not None
        assert result.error.startswith(message)
        assert "private output path" not in result.error


def test_cancellation_during_output_scan_prevents_processing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"pdf")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    token = batch_processor.CancellationToken()
    original_iterdir = Path.iterdir

    def cancel_during_scan(path: Path):
        if path == output_directory:
            token.cancel()
        return original_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", cancel_during_scan)
    monkeypatch.setattr(
        batch_processor,
        "unlock_pdf",
        lambda *_args, **_kwargs: pytest.fail(
            "Processing started after cancellation during output validation"
        ),
    )

    summary = batch_processor.process_batch(
        (source,),
        output_directory,
        (),
        cancellation_token=token,
    )

    assert summary.total == summary.cancelled == 1
    assert summary.results[0].status is FileStatus.CANCELLED


@pytest.mark.parametrize("cancel_before_start", [True, False])
def test_batch_cancellation_marks_unprocessed_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cancel_before_start: bool,
) -> None:
    sources = tuple(tmp_path / f"{index}.pdf" for index in range(3))
    for source in sources:
        source.write_bytes(b"pdf")
    token = batch_processor.CancellationToken()
    calls: list[Path] = []

    def fake_unlock(
        source: Path,
        _output_directory: Path,
        _passwords: tuple[str, ...],
        *,
        destination: Path | None = None,
        expected_source=None,
        cancellation_token: batch_processor.CancellationToken | None = None,
    ) -> ProcessingResult:
        calls.append(source)
        assert destination is not None
        assert cancellation_token is token
        result = ProcessingResult(source, destination, FileStatus.UNLOCKED)
        if len(calls) == 1:
            token.cancel()
        return result

    monkeypatch.setattr(batch_processor, "unlock_pdf", fake_unlock)
    if cancel_before_start:
        token.cancel()

    summary = batch_processor.process_batch(
        sources,
        tmp_path / "output",
        (),
        cancellation_token=token,
    )

    if cancel_before_start:
        assert calls == []
        assert [result.status for result in summary.results] == [
            FileStatus.CANCELLED,
            FileStatus.CANCELLED,
            FileStatus.CANCELLED,
        ]
    else:
        assert calls == [sources[0]]
        assert [result.status for result in summary.results] == [
            FileStatus.UNLOCKED,
            FileStatus.CANCELLED,
            FileStatus.CANCELLED,
        ]
    expected_cancelled = 3 if cancel_before_start else 2
    assert summary.cancelled == expected_cancelled


def test_batch_progress_includes_discovery_failures_and_cancelled_items(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"pdf")
    invalid = tmp_path / "invalid.txt"
    invalid.write_text("not pdf", encoding="utf-8")
    progress: list[tuple[int, int, ProcessingResult]] = []
    token = batch_processor.CancellationToken()

    def cancel_after_invalid(
        completed: int,
        total: int,
        result: ProcessingResult,
    ) -> None:
        progress.append((completed, total, result))
        if result.source == invalid:
            token.cancel()

    monkeypatch.setattr(
        batch_processor,
        "unlock_pdf",
        lambda *_args, **_kwargs: pytest.fail("Cancelled file was processed"),
    )

    summary = batch_processor.process_batch(
        (invalid, source),
        tmp_path / "output",
        (),
        cancellation_token=token,
        progress_callback=cancel_after_invalid,
    )

    assert [(done, total) for done, total, _ in progress] == [(1, 2), (2, 2)]
    assert [result.status for _, _, result in progress] == [
        FileStatus.INVALID_PDF,
        FileStatus.CANCELLED,
    ]
    assert summary.total == 2
    assert summary.failed == 1
    assert summary.cancelled == 1


def test_batch_propagates_progress_callback_errors(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"pdf")

    def fail_progress(
        _completed: int,
        _total: int,
        _result: ProcessingResult,
    ) -> None:
        raise RuntimeError("progress callback failed")

    with pytest.raises(RuntimeError, match="progress callback failed"):
        batch_processor.process_batch(
            (source,),
            tmp_path / "output",
            (),
            progress_callback=fail_progress,
        )


def test_empty_batch_has_zero_counts_and_no_progress_events(
    tmp_path: Path,
) -> None:
    progress: list[ProcessingResult] = []
    batch_sizes: list[int] = []

    summary = batch_processor.process_batch(
        (),
        tmp_path,
        (),
        batch_started_callback=batch_sizes.append,
        progress_callback=lambda _completed, _total, result: progress.append(result),
    )

    assert summary.total == 0
    assert summary.failed == 0
    assert summary.cancelled == 0
    assert summary.elapsed_seconds >= 0
    assert batch_sizes == [0]
    assert progress == []


def test_batch_modules_import_without_qt_or_pikepdf() -> None:
    import_guard = """
import builtins

real_import = builtins.__import__

def guarded_import(name, *args, **kwargs):
    if name.partition(".")[0] in {"PySide6", "pikepdf"}:
        raise AssertionError(f"Unexpected optional import: {name}")
    return real_import(name, *args, **kwargs)

builtins.__import__ = guarded_import
from pdf_unlocker.core import batch_processor, discovery
assert hasattr(batch_processor, "process_batch")
assert hasattr(discovery, "discover_pdfs")
"""
    result = subprocess.run(
        [sys.executable, "-c", import_guard],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0
    assert "Unexpected optional import" not in result.stderr
