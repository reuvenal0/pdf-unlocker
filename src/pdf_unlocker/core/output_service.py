"""Safe temporary-output and no-clobber publication helpers."""

import os
import tempfile
from pathlib import Path


class SourceDestinationAliasError(ValueError):
    """The output path resolves to the source file."""


class UnsafeDestinationError(ValueError):
    """The destination path is a symbolic link or cannot be resolved safely."""


class TemporaryOutputCleanupError(OSError):
    """A temporary output could not be removed safely."""


def validate_destination(source: Path, destination: Path) -> None:
    if destination.is_symlink():
        raise UnsafeDestinationError("The destination is a symbolic link.")

    try:
        source_resolved = source.resolve(strict=True)
    except RuntimeError:
        raise OSError("The source path cannot be resolved.") from None
    try:
        destination_resolved = destination.resolve(strict=False)
    except RuntimeError:
        raise UnsafeDestinationError(
            "The destination path cannot be resolved safely."
        ) from None
    if source_resolved == destination_resolved:
        raise SourceDestinationAliasError(
            "The destination resolves to the source file."
        )

    if destination.exists():
        if os.path.samefile(source, destination):
            raise SourceDestinationAliasError(
                "The destination refers to the source file."
            )
        raise FileExistsError("The destination already exists.")


def create_temporary_output(output_directory: Path) -> Path:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".pdf-unlocker-",
        suffix=".tmp",
        dir=output_directory,
    )
    temporary = Path(temporary_name)
    try:
        os.close(descriptor)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
    return temporary


def publish_output(temporary: Path, destination: Path) -> None:
    os.link(temporary, destination)
    try:
        temporary.unlink()
    except OSError as cleanup_error:
        try:
            if os.path.samefile(temporary, destination):
                destination.unlink()
        except OSError as rollback_error:
            raise TemporaryOutputCleanupError(
                "Unable to clean up temporary output after publication."
            ) from rollback_error
        raise TemporaryOutputCleanupError(
            "Unable to clean up temporary output after publication."
        ) from cleanup_error


def cleanup_temporary_output(temporary: Path) -> None:
    temporary.unlink(missing_ok=True)
