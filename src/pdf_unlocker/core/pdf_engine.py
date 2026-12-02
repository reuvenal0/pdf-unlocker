"""PDF engine contract."""

from pathlib import Path

from pdf_unlocker.models import ProcessingResult


def unlock_pdf(
    source: Path,
    output_directory: Path,
    passwords: tuple[str, ...],
) -> ProcessingResult:
    raise NotImplementedError("PDF engine implementation is pending")
