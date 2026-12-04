"""PDF engine contract and authentication helpers."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO

from pdf_unlocker.core import output_service
from pdf_unlocker.core.cancellation import CancellationToken
from pdf_unlocker.core.discovery import DiscoveredFile
from pdf_unlocker.core.local_paths import is_supported_local_path
from pdf_unlocker.models import FileStatus, ProcessingResult

if TYPE_CHECKING:
    import pikepdf


@dataclass(slots=True)
class _AuthenticationOutcome:
    pdf: pikepdf.Pdf | None
    result: ProcessingResult | None
    attempts: int


class OutputVerificationError(Exception):
    """A generated PDF did not pass the required output checks."""


def _open_pdf(source: Path | BinaryIO, password: str) -> pikepdf.Pdf:
    import pikepdf

    return pikepdf.Pdf.open(source, password=password)


def _authenticate_source(
    source: Path,
    passwords: tuple[str, ...],
    cancellation_token: CancellationToken | None = None,
    *,
    stream: BinaryIO | None = None,
) -> _AuthenticationOutcome:
    import pikepdf

    if cancellation_token is not None and cancellation_token.is_cancelled:
        return _authentication_failure(
            source,
            FileStatus.CANCELLED,
            0,
            "Processing was cancelled.",
        )

    def open_candidate(password: str) -> pikepdf.Pdf:
        if stream is not None:
            stream.seek(0)
        return _open_pdf(stream if stream is not None else source, password)

    try:
        with open_candidate("") as probe:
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
        if cancellation_token is not None and cancellation_token.is_cancelled:
            return _authentication_failure(
                source,
                FileStatus.CANCELLED,
                attempts,
                "Processing was cancelled.",
            )
        if password in seen_passwords:
            continue
        seen_passwords.add(password)
        attempts += 1

        try:
            pdf = open_candidate(password)
        except pikepdf.PasswordError:
            if cancellation_token is not None and cancellation_token.is_cancelled:
                return _authentication_failure(
                    source,
                    FileStatus.CANCELLED,
                    attempts,
                    "Processing was cancelled.",
                )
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

        if cancellation_token is not None and cancellation_token.is_cancelled:
            pdf.close()
            return _authentication_failure(
                source,
                FileStatus.CANCELLED,
                attempts,
                "Processing was cancelled.",
            )
        return _AuthenticationOutcome(pdf=pdf, result=None, attempts=attempts)

    if cancellation_token is not None and cancellation_token.is_cancelled:
        return _authentication_failure(
            source,
            FileStatus.CANCELLED,
            attempts,
            "Processing was cancelled.",
        )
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


def _cancelled_result(source: Path, attempts: int = 0) -> ProcessingResult:
    return ProcessingResult(
        source=source,
        destination=None,
        status=FileStatus.CANCELLED,
        attempts=attempts,
        error="Processing was cancelled.",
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


def _verify_output(output: Path | BinaryIO, expected_page_count: int) -> None:
    import pikepdf

    try:
        if isinstance(output, Path):
            size = output.stat().st_size
        else:
            output.flush()
            size = os.fstat(output.fileno()).st_size
            output.seek(0)
        if size == 0:
            raise OutputVerificationError("The generated PDF is empty.")
        with _open_pdf(output, "") as pdf:
            if pdf.is_encrypted:
                raise OutputVerificationError("The generated PDF is still encrypted.")
            if len(pdf.pages) != expected_page_count:
                raise OutputVerificationError(
                    "The generated PDF has an unexpected page count."
                )
    except OutputVerificationError:
        raise
    except (OSError, pikepdf.PikepdfError):
        raise OutputVerificationError(
            "The generated PDF could not be verified."
        ) from None


def unlock_pdf(
    source: Path,
    output_directory: Path,
    passwords: tuple[str, ...],
    *,
    destination: Path | None = None,
    cancellation_token: CancellationToken | None = None,
    expected_source: DiscoveredFile | None = None,
) -> ProcessingResult:
    if cancellation_token is not None and cancellation_token.is_cancelled:
        return _cancelled_result(source)
    destination = destination or output_directory / source.name

    if not all(
        is_supported_local_path(path)
        for path in (source, output_directory, destination)
    ):
        return ProcessingResult(
            source,
            None,
            FileStatus.IO_ERROR,
            error="Choose local input and output paths.",
        )

    try:
        if source.is_symlink() or source.is_junction():
            raise OSError("Linked PDFs are not processed.")
        if not all(
            is_supported_local_path(path.resolve())
            for path in (source, output_directory)
        ):
            raise OSError("Unsupported resolved path.")
        if destination.parent.resolve() != output_directory.resolve():
            return ProcessingResult(
                source=source,
                destination=None,
                status=FileStatus.NAME_COLLISION,
                error="The output path must be inside the output folder.",
            )
    except (OSError, RuntimeError) as error:
        return ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.IO_ERROR,
            error=output_service.output_error_message(
                error, "Unable to prepare the output location."
            ),
        )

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

    try:
        flags = (
            os.O_RDONLY
            | getattr(os, "O_BINARY", 0)
            | getattr(os, "O_NONBLOCK", 0)
            | getattr(os, "O_NOFOLLOW", 0)
        )
        descriptor = os.open(source, flags)
        try:
            stream = os.fdopen(descriptor, "rb")
        except BaseException:
            os.close(descriptor)
            raise
    except OSError:
        return ProcessingResult(
            source, None, FileStatus.IO_ERROR, error="Unable to read the input PDF."
        )
    with stream:
        try:
            current = os.fstat(stream.fileno())
            unchanged = expected_source is None or expected_source.matches(current)
        except OSError:
            unchanged = False
            current = None
        if not unchanged or current is None or not stat.S_ISREG(current.st_mode):
            return ProcessingResult(
                source,
                None,
                FileStatus.IO_ERROR,
                error="The selected PDF changed or is no longer available.",
            )
        return _unlock_open_source(
            source, stream, output_directory, passwords, destination, cancellation_token
        )


def _unlock_open_source(
    source: Path,
    stream: BinaryIO,
    output_directory: Path,
    passwords: tuple[str, ...],
    destination: Path,
    cancellation_token: CancellationToken | None,
) -> ProcessingResult:
    authentication = _authenticate_source(
        source, passwords, cancellation_token, stream=stream
    )
    if authentication.result is not None:
        return authentication.result
    assert authentication.pdf is not None

    if cancellation_token is not None and cancellation_token.is_cancelled:
        authentication.pdf.close()
        return _cancelled_result(source, authentication.attempts)

    import pikepdf

    temporary: output_service.StagedOutput | None = None
    result: ProcessingResult | None = None
    try:
        with authentication.pdf as pdf:
            expected_page_count = len(pdf.pages)
            temporary = output_service.create_temporary_output(output_directory)
            if cancellation_token is not None and cancellation_token.is_cancelled:
                result = _cancelled_result(source, authentication.attempts)
            else:
                pdf.save(temporary.stream, encryption=False)
        assert temporary is not None
        if result is None and cancellation_token is not None:
            if cancellation_token.is_cancelled:
                result = _cancelled_result(source, authentication.attempts)
        if result is None:
            _verify_output(temporary.stream, expected_page_count)
            if cancellation_token is not None and cancellation_token.is_cancelled:
                result = _cancelled_result(source, authentication.attempts)
        if result is None:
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
    except OutputVerificationError:
        result = ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.VERIFICATION_FAILED,
            attempts=authentication.attempts,
            error="The generated PDF failed verification.",
        )
    except (
        OSError,
        output_service.SourceDestinationAliasError,
        output_service.UnsafeDestinationError,
    ) as error:
        result = ProcessingResult(
            source=source,
            destination=None,
            status=FileStatus.IO_ERROR,
            attempts=authentication.attempts,
            error=output_service.output_error_message(
                error, "Unable to create the output PDF."
            ),
        )
    except pikepdf.PikepdfError:
        result = ProcessingResult(
            source=source,
            destination=None,
            status=(
                FileStatus.INVALID_PDF if temporary is None else FileStatus.IO_ERROR
            ),
            attempts=authentication.attempts,
            error=(
                "The PDF is invalid or could not be parsed."
                if temporary is None
                else "Unable to create the output PDF."
            ),
        )
    finally:
        if temporary is not None:
            try:
                output_service.cleanup_temporary_output(temporary)
            except OSError:
                if result is not None:
                    result = replace(
                        result, warning="Unable to remove the temporary output file."
                    )

    assert result is not None
    return result
