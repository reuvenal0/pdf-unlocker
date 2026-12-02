"""PDF engine contract and authentication helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from pdf_unlocker.core import output_service
from pdf_unlocker.models import FileStatus, ProcessingResult

if TYPE_CHECKING:
    import pikepdf


@dataclass(slots=True)
class _AuthenticationOutcome:
    pdf: pikepdf.Pdf | None
    result: ProcessingResult | None
    attempts: int


def _open_pdf(source: Path, password: str) -> pikepdf.Pdf:
    import pikepdf

    return pikepdf.Pdf.open(source, password=password)


def _authenticate_source(
    source: Path,
    passwords: tuple[str, ...],
) -> _AuthenticationOutcome:
    import pikepdf

    try:
        with _open_pdf(source, "") as probe:
            if not probe.is_encrypted:
                return _AuthenticationOutcome(
                    pdf=None,
                    result=ProcessingResult(
                        source=source,
                        destination=None,
                        status=FileStatus.ALREADY_UNLOCKED,
                    ),
                    attempts=0,
                )
    except pikepdf.PasswordError:
        pass
    except OSError:
        return _authentication_failure(
            source,
            FileStatus.IO_ERROR,
            0,
            "Unable to read the input PDF.",
        )
    except pikepdf.PikepdfError as error:
        return _authentication_failure(
            source,
            _classify_pdf_error(error),
            0,
            _pdf_error_message(error),
        )

    attempts = 0
    seen_passwords: set[str] = set()
    for password in passwords:
        if password in seen_passwords:
            continue
        seen_passwords.add(password)
        attempts += 1

        try:
            pdf = _open_pdf(source, password)
        except pikepdf.PasswordError:
            continue
        except OSError:
            return _authentication_failure(
                source,
                FileStatus.IO_ERROR,
                attempts,
                "Unable to read the input PDF.",
            )
        except pikepdf.PikepdfError as error:
            return _authentication_failure(
                source,
                _classify_pdf_error(error),
                attempts,
                _pdf_error_message(error),
            )

        if not pdf.is_encrypted:
            pdf.close()
            return _AuthenticationOutcome(
                pdf=None,
                result=ProcessingResult(
                    source=source,
                    destination=None,
                    status=FileStatus.ALREADY_UNLOCKED,
                    attempts=attempts,
                ),
                attempts=attempts,
            )

        return _AuthenticationOutcome(pdf=pdf, result=None, attempts=attempts)

    return _authentication_failure(
        source,
        FileStatus.WRONG_PASSWORD,
        attempts,
        "None of the supplied passwords were accepted.",
    )


def _authentication_failure(
    source: Path,
    status: FileStatus,
    attempts: int,
    error: str,
) -> _AuthenticationOutcome:
    return _AuthenticationOutcome(
        pdf=None,
        result=ProcessingResult(
            source=source,
            destination=None,
            status=status,
            attempts=attempts,
            error=error,
        ),
        attempts=attempts,
    )


def _classify_pdf_error(error: Exception) -> FileStatus:
    message = str(error).casefold()
    unsupported_markers = (
        "unsupported encryption",
        "unsupported security handler",
        "unsupported crypt filter",
    )
    if any(marker in message for marker in unsupported_markers):
        return FileStatus.UNSUPPORTED_ENCRYPTION
    return FileStatus.INVALID_PDF


def _pdf_error_message(error: Exception) -> str:
    if _classify_pdf_error(error) is FileStatus.UNSUPPORTED_ENCRYPTION:
        return "The PDF uses unsupported encryption."
    return "The PDF is invalid or could not be parsed."


def unlock_pdf(
    source: Path,
    output_directory: Path,
    passwords: tuple[str, ...],
) -> ProcessingResult:
    destination = output_directory / source.name

    try:
        output_service.validate_destination(source, destination)
    except output_service.SourceDestinationAliasError:
        return ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.NAME_COLLISION,
            error="The output path conflicts with the source file.",
        )
    except output_service.UnsafeDestinationError:
        return ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.NAME_COLLISION,
            error="The output path is not safe to use.",
        )
    except FileExistsError:
        return ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.OUTPUT_EXISTS,
            error="An output file with this name already exists.",
        )
    except OSError:
        return ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.IO_ERROR,
            error="Unable to prepare the output location.",
        )

    authentication = _authenticate_source(source, passwords)
    if authentication.result is not None:
        return authentication.result
    assert authentication.pdf is not None

    import pikepdf

    temporary: Path | None = None
    result: ProcessingResult | None = None
    try:
        with authentication.pdf as pdf:
            temporary = output_service.create_temporary_output(output_directory)
            pdf.save(temporary, encryption=False)
        output_service.publish_output(temporary, destination)
        result = ProcessingResult(
            source=source,
            destination=destination,
            status=FileStatus.UNLOCKED,
            attempts=authentication.attempts,
        )
    except FileExistsError:
        result = ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.OUTPUT_EXISTS,
            attempts=authentication.attempts,
            error="An output file with this name already exists.",
        )
    except (
        OSError,
        pikepdf.PikepdfError,
        output_service.SourceDestinationAliasError,
        output_service.UnsafeDestinationError,
    ):
        result = ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.IO_ERROR,
            attempts=authentication.attempts,
            error="Unable to create the output PDF.",
        )
    finally:
        if temporary is not None:
            try:
                output_service.cleanup_temporary_output(temporary)
            except OSError:
                result = ProcessingResult(
                    source=source,
                    destination=None,
                    status=FileStatus.IO_ERROR,
                    attempts=authentication.attempts,
                    error="Unable to clean up temporary output.",
                )

    assert result is not None
    return result
