"""Safe temporary-output and no-clobber publication helpers."""

import os
import stat
import sys
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4


class SourceDestinationAliasError(ValueError):
    """The output path resolves to the source file."""


class UnsafeDestinationError(ValueError):
    """The destination path is a symbolic link or cannot be resolved safely."""


def output_error_message(error: Exception, fallback: str) -> str:
    """Describe an output failure without exposing paths or exception details."""
    if not isinstance(error, PermissionError):
        return fallback

    message = (
        "Access to the output folder was denied. Choose another writable output folder."
    )
    if sys.platform == "win32":
        message += (
            " Check Windows Security > Protection history for a "
            "Controlled folder access block."
        )
    return message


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


def _remove_staging_directory(
    name: str, parent_fd: int, identity: os.stat_result
) -> None:
    try:
        current = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    if not stat.S_ISDIR(current.st_mode) or not os.path.samestat(identity, current):
        raise OSError("The staging directory changed before cleanup.")
    os.rmdir(name, dir_fd=parent_fd)


class StagedOutput:
    """Keep the verified stream inside a private directory on the output volume."""

    def __init__(self, output_directory: Path) -> None:
        self._resources = ExitStack()
        self._parent_fd: int | None = None
        self._stage_fd: int | None = None
        output_directory = output_directory.resolve(strict=True)
        if sys.platform == "win32":
            from pdf_unlocker.core.windows_staging import create_private_directory

            stage = output_directory / f".pdf-unlocker-{uuid4().hex}"
            with self._resources as resources:
                resources.enter_context(
                    create_private_directory(output_directory, stage)
                )
                self.path = stage / "output.tmp"
                self.stream = resources.enter_context(self.path.open("x+b"))
                self._resources = resources.pop_all()
        else:
            with self._resources as resources:
                parent_fd = os.open(output_directory, os.O_RDONLY | os.O_DIRECTORY)
                resources.callback(os.close, parent_fd)
                stage_name = f".pdf-unlocker-{uuid4().hex}"
                os.mkdir(stage_name, mode=0o700, dir_fd=parent_fd)
                identity = os.stat(stage_name, dir_fd=parent_fd, follow_symlinks=False)
                resources.callback(
                    _remove_staging_directory, stage_name, parent_fd, identity
                )
                stage_fd = os.open(
                    stage_name,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                    dir_fd=parent_fd,
                )
                resources.callback(os.close, stage_fd)
                details = os.fstat(stage_fd)
                if (
                    not os.path.samestat(identity, details)
                    or details.st_uid != os.geteuid()
                    or stat.S_IMODE(details.st_mode) != 0o700
                ):
                    raise PermissionError(
                        "The output staging directory is not private."
                    )
                fd = os.open(
                    "output.tmp",
                    os.O_RDWR | os.O_CREAT | os.O_EXCL,
                    0o600,
                    dir_fd=stage_fd,
                )
                resources.callback(os.unlink, "output.tmp", dir_fd=stage_fd)
                try:
                    stream = os.fdopen(fd, "w+b")
                except BaseException:
                    os.close(fd)
                    raise
                self.stream = resources.enter_context(stream)
                self.path = output_directory / stage_name / "output.tmp"
                self._stage_fd = stage_fd
                self._parent_fd = parent_fd
                self._resources = resources.pop_all()

    def publish(self, destination: Path) -> None:
        verified = os.fstat(self.stream.fileno())
        staged = os.stat(
            self.path if self._stage_fd is None else self.path.name,
            dir_fd=self._stage_fd,
            follow_symlinks=False,
        )
        if not stat.S_ISREG(staged.st_mode) or not os.path.samestat(verified, staged):
            raise OSError("The staged output changed before publication.")
        if self._stage_fd is None:
            os.link(self.path, self.path.parent.parent / destination.name)
        else:
            os.link(
                self.path.name,
                destination.name,
                src_dir_fd=self._stage_fd,
                dst_dir_fd=self._parent_fd,
                follow_symlinks=False,
            )

    def close(self) -> None:
        self._resources.close()


def create_temporary_output(output_directory: Path) -> StagedOutput:
    return StagedOutput(output_directory)


def publish_output(temporary: StagedOutput, destination: Path) -> None:
    temporary.publish(destination)


def cleanup_temporary_output(temporary: StagedOutput) -> None:
    temporary.close()
