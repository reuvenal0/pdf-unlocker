"""Sequential PDF batch processing and cooperative cancellation."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from time import perf_counter

from pdf_unlocker.core import output_service
from pdf_unlocker.core.cancellation import CancellationToken
from pdf_unlocker.core.discovery import DiscoveryResult, discover_pdfs
from pdf_unlocker.core.local_paths import is_supported_local_path
from pdf_unlocker.core.pdf_engine import unlock_pdf
from pdf_unlocker.models import BatchSummary, FileStatus, ProcessingResult

ProgressCallback = Callable[[int, int, ProcessingResult], None]
BatchStartedCallback = Callable[[int], None]
FileStartedCallback = Callable[[Path], None]
_OUTPUT_PREPARATION_ERROR = "Unable to prepare the output location."


def _cancelled_result(source: Path) -> ProcessingResult:
    return ProcessingResult(
        source=source,
        destination=None,
        status=FileStatus.CANCELLED,
        error="Processing was cancelled.",
    )


def _output_error(source: Path, message: str) -> ProcessingResult:
    return ProcessingResult(
        source=source,
        destination=None,
        status=FileStatus.IO_ERROR,
        error=message,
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
            return destination
        index += 1


def process_batch(
    inputs: Iterable[Path] | DiscoveryResult,
    output_directory: Path,
    passwords: tuple[str, ...],
    *,
    recursive: bool = False,
    cancellation_token: CancellationToken | None = None,
    batch_started_callback: BatchStartedCallback | None = None,
    file_started_callback: FileStartedCallback | None = None,
    progress_callback: ProgressCallback | None = None,
) -> BatchSummary:
    """Discover and process PDF files sequentially, isolating terminal results."""
    started_at = perf_counter()
    discovery = (
        inputs
        if isinstance(inputs, DiscoveryResult)
        else discover_pdfs(inputs, recursive=recursive)
    )
    token = (
        cancellation_token if cancellation_token is not None else CancellationToken()
    )
    results: list[ProcessingResult] = []
    total = len(discovery.errors) + len(discovery.entries)
    reserved_names: set[str] = set()
    if batch_started_callback is not None:
        batch_started_callback(total)

    def record(result: ProcessingResult) -> None:
        results.append(result)
        if progress_callback is not None:
            progress_callback(len(results), total, result)

    for error in discovery.errors:
        record(error)

    destination_scan_complete = False
    destination_scan_failure: str | None = None
    for entry in discovery.entries:
        source = entry.path
        if token.is_cancelled:
            record(_cancelled_result(source))
            continue
        if not entry.is_unchanged():
            record(
                ProcessingResult(
                    source=source,
                    destination=None,
                    status=FileStatus.IO_ERROR,
                    error="The selected PDF changed or is no longer available.",
                )
            )
            continue
        if not destination_scan_complete:
            destination_scan_complete = True
            try:
                if not is_supported_local_path(output_directory):
                    raise OSError("Unsupported output path.")
                reserved_names.update(
                    child.name.casefold() for child in output_directory.iterdir()
                )
            except FileNotFoundError:
                pass
            except OSError as error:
                destination_scan_failure = output_service.output_error_message(
                    error, _OUTPUT_PREPARATION_ERROR
                )

        if token.is_cancelled:
            record(_cancelled_result(source))
            continue
        if destination_scan_failure is not None:
            record(_output_error(source, destination_scan_failure))
            continue

        try:
            destination = _candidate_destination(
                source,
                output_directory,
                reserved_names,
            )
        except (OSError, RuntimeError) as error:
            message = output_service.output_error_message(
                error, _OUTPUT_PREPARATION_ERROR
            )
            record(_output_error(source, message))
            continue
        if file_started_callback is not None:
            file_started_callback(source)
        if token.is_cancelled:
            record(_cancelled_result(source))
            continue
        try:
            if cancellation_token is None:
                result = unlock_pdf(
                    source,
                    output_directory,
                    passwords,
                    destination=destination,
                    expected_source=entry,
                )
            else:
                result = unlock_pdf(
                    source,
                    output_directory,
                    passwords,
                    destination=destination,
                    cancellation_token=token,
                    expected_source=entry,
                )
        except Exception:
            result = ProcessingResult(
                source=source,
                destination=None,
                status=FileStatus.UNEXPECTED_ERROR,
                error="An unexpected processing error occurred.",
            )
        if result.status is FileStatus.UNLOCKED:
            reserved_names.add(destination.name.casefold())
        record(result)

    return BatchSummary(tuple(results), elapsed_seconds=perf_counter() - started_at)
