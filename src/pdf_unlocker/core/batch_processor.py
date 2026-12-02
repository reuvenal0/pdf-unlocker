"""Sequential PDF batch processing and cooperative cancellation."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from threading import Event

from pdf_unlocker.core.discovery import discover_pdfs
from pdf_unlocker.core.pdf_engine import unlock_pdf
from pdf_unlocker.models import BatchSummary, FileStatus, ProcessingResult

ProgressCallback = Callable[[int, int, ProcessingResult], None]


class CancellationToken:
    """Thread-safe cancellation signal checked between PDF operations."""

    def __init__(self) -> None:
        self._event = Event()

    def cancel(self) -> None:
        """Request cancellation of work that has not started yet."""
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        """Whether cancellation has been requested."""
        return self._event.is_set()


def _cancelled_result(source: Path) -> ProcessingResult:
    return ProcessingResult(
        source=source,
        destination=None,
        status=FileStatus.CANCELLED,
        error="Processing was cancelled.",
    )


def _output_error(source: Path) -> ProcessingResult:
    return ProcessingResult(
        source=source,
        destination=None,
        status=FileStatus.IO_ERROR,
        error="Unable to prepare the output location.",
    )


def _candidate_destination(
    source: Path,
    output_directory: Path,
    reserved_names: set[str],
) -> Path:
    stem = source.stem
    suffix = source.suffix
    index = 1
    while True:
        filename = (
            source.name if index == 1 else f"{stem} ({index}).{suffix.lstrip('.')}"
        )
        key = filename.casefold()
        destination = output_directory / filename
        if (
            key not in reserved_names
            and not destination.exists()
            and not destination.is_symlink()
        ):
            reserved_names.add(key)
            return destination
        index += 1


def process_batch(
    inputs: Iterable[Path],
    output_directory: Path,
    passwords: tuple[str, ...],
    *,
    recursive: bool = False,
    cancellation_token: CancellationToken | None = None,
    progress_callback: ProgressCallback | None = None,
) -> BatchSummary:
    """Discover and process PDF files sequentially, isolating terminal results."""
    discovery = discover_pdfs(inputs, recursive=recursive)
    token = cancellation_token or CancellationToken()
    results: list[ProcessingResult] = []
    total = len(discovery.errors) + len(discovery.files)
    reserved_names: set[str] = set()

    def record(result: ProcessingResult) -> None:
        results.append(result)
        if progress_callback is not None:
            progress_callback(len(results), total, result)

    for error in discovery.errors:
        record(error)

    destination_scan_complete = False
    destination_scan_failed = False
    for source in discovery.files:
        if token.is_cancelled:
            record(_cancelled_result(source))
            continue
        if not destination_scan_complete:
            destination_scan_complete = True
            try:
                reserved_names.update(
                    child.name.casefold() for child in output_directory.iterdir()
                )
            except FileNotFoundError:
                pass
            except OSError:
                destination_scan_failed = True

        if token.is_cancelled:
            record(_cancelled_result(source))
            continue
        if destination_scan_failed:
            record(_output_error(source))
            continue

        try:
            destination = _candidate_destination(
                source,
                output_directory,
                reserved_names,
            )
        except (OSError, RuntimeError):
            record(_output_error(source))
            continue
        try:
            result = unlock_pdf(
                source,
                output_directory,
                passwords,
                destination=destination,
            )
        except Exception:
            result = ProcessingResult(
                source=source,
                destination=None,
                status=FileStatus.UNEXPECTED_ERROR,
                error="An unexpected processing error occurred.",
            )
        record(result)

    return BatchSummary(tuple(results))
