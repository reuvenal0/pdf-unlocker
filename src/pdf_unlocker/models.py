"""Domain models for PDF processing."""

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class FileStatus(StrEnum):
    """Terminal and transient file-processing statuses."""

    PENDING = "pending"
    PROCESSING = "processing"
    UNLOCKED = "unlocked"
    WRONG_PASSWORD = "wrong_password"
    ALREADY_UNLOCKED = "already_unlocked"
    OUTPUT_EXISTS = "output_exists"
    NAME_COLLISION = "name_collision"
    INVALID_PDF = "invalid_pdf"
    IO_ERROR = "io_error"
    UNSUPPORTED_ENCRYPTION = "unsupported_encryption"
    VERIFICATION_FAILED = "verification_failed"
    CANCELLED = "cancelled"
    UNEXPECTED_ERROR = "unexpected_error"


@dataclass(frozen=True, slots=True)
class ProcessingResult:
    """Structured result of processing one PDF file.

    ``error`` must be a controlled, sanitized message, never raw exception text
    or a password. The model cannot verify this; the PDF engine must map errors
    to safe messages before constructing a result.
    """

    source: Path
    destination: Path | None
    status: FileStatus
    attempts: int = 0
    error: str | None = field(default=None, repr=False)
    warning: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.attempts < 0:
            raise ValueError("Processing attempts cannot be negative.")
        if self.status is FileStatus.UNLOCKED and self.destination is None:
            raise ValueError("An unlocked result requires a destination.")


@dataclass(frozen=True, slots=True)
class BatchSummary:
    """Immutable aggregate of terminal results from one batch."""

    results: tuple[ProcessingResult, ...]
    elapsed_seconds: float = 0.0

    def __post_init__(self) -> None:
        results = tuple(self.results)
        object.__setattr__(self, "results", results)
        if self.elapsed_seconds < 0:
            raise ValueError("Elapsed processing time cannot be negative.")
        if any(
            result.status in (FileStatus.PENDING, FileStatus.PROCESSING)
            for result in results
        ):
            raise ValueError("Batch summaries require terminal processing results.")

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def unlocked(self) -> int:
        return sum(result.status is FileStatus.UNLOCKED for result in self.results)

    @property
    def already_unlocked(self) -> int:
        return sum(
            result.status is FileStatus.ALREADY_UNLOCKED for result in self.results
        )

    @property
    def cancelled(self) -> int:
        return sum(result.status is FileStatus.CANCELLED for result in self.results)

    @property
    def failed(self) -> int:
        return self.total - self.unlocked - self.already_unlocked - self.cancelled
