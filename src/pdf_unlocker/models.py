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

    def __post_init__(self) -> None:
        if self.attempts < 0:
            raise ValueError("Processing attempts cannot be negative.")
        if self.status is FileStatus.UNLOCKED and self.destination is None:
            raise ValueError("An unlocked result requires a destination.")
