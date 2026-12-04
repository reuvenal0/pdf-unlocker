"""Deterministic, Qt-independent input-file discovery."""

from __future__ import annotations

import os
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from pdf_unlocker.core.local_paths import is_supported_local_path
from pdf_unlocker.models import FileStatus, ProcessingResult


@dataclass(frozen=True, slots=True)
class DiscoveredFile:
    path: Path
    details: os.stat_result

    def is_unchanged(self) -> bool:
        try:
            current = self.path.stat()
        except OSError:
            return False
        return self.matches(current)

    def matches(self, current: os.stat_result) -> bool:
        return stat.S_ISREG(current.st_mode) and _file_version(
            current
        ) == _file_version(self.details)


def _file_version(details: os.stat_result) -> tuple[int, int, int, int]:
    return details.st_dev, details.st_ino, details.st_size, details.st_mtime_ns


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    """PDF inputs and independent errors encountered while discovering them."""

    entries: tuple[DiscoveredFile, ...]
    errors: tuple[ProcessingResult, ...]

    @property
    def files(self) -> tuple[Path, ...]:
        return tuple(entry.path for entry in self.entries)


def _failure(path: Path, status: FileStatus, message: str) -> ProcessingResult:
    return ProcessingResult(
        source=path,
        destination=None,
        status=status,
        error=message,
    )


def _identity(resolved: Path, details: os.stat_result) -> tuple[int, int] | str:
    if details.st_ino:
        return details.st_dev, details.st_ino
    return os.path.normcase(str(resolved))


def discover_pdfs(
    inputs: Iterable[Path],
    *,
    recursive: bool = False,
) -> DiscoveryResult:
    """Discover unique PDF files in input order without following directory links."""
    files: list[DiscoveredFile] = []
    errors: list[ProcessingResult] = []
    identities: set[tuple[int, int] | str] = set()
    visited_directories: set[tuple[int, int] | str] = set()

    def add_pdf(path: Path) -> None:
        if path.suffix.casefold() != ".pdf":
            return
        try:
            if (
                not is_supported_local_path(path)
                or path.is_symlink()
                or path.is_junction()
            ):
                raise OSError("Unsupported input path.")
            if not path.is_file():
                errors.append(
                    _failure(path, FileStatus.IO_ERROR, "Unable to read the input.")
                )
                return
            resolved = path.resolve(strict=True)
            details = resolved.stat()
            if not stat.S_ISREG(details.st_mode):
                raise OSError("Input is no longer a regular file.")
            identity = _identity(resolved, details)
        except (OSError, RuntimeError):
            errors.append(
                _failure(path, FileStatus.IO_ERROR, "Unable to read the input.")
            )
            return
        if identity not in identities:
            identities.add(identity)
            files.append(DiscoveredFile(path, details))

    def scan_directory(root: Path) -> None:
        pending = [root]
        while pending:
            directory = pending.pop()
            try:
                if directory.is_symlink() or directory.is_junction():
                    continue
                resolved = directory.resolve(strict=True)
                if not is_supported_local_path(resolved):
                    raise OSError("Unsupported folder path.")
                identity = _identity(resolved, resolved.stat())
                if identity in visited_directories:
                    continue
                visited_directories.add(identity)
                children = sorted(
                    directory.iterdir(),
                    key=lambda child: (child.name.casefold(), child.name),
                )
            except (OSError, RuntimeError):
                errors.append(
                    _failure(
                        directory,
                        FileStatus.IO_ERROR,
                        "Unable to read the selected folder.",
                    )
                )
                continue

            subdirectories: list[Path] = []
            for child in children:
                try:
                    if child.is_junction():
                        continue
                    if child.is_symlink():
                        if child.suffix.casefold() == ".pdf":
                            errors.append(
                                _failure(
                                    child,
                                    FileStatus.IO_ERROR,
                                    "Linked PDFs are not processed.",
                                )
                            )
                    elif child.is_dir():
                        if recursive:
                            subdirectories.append(child)
                    elif child.is_file():
                        add_pdf(child)
                    elif child.suffix.casefold() == ".pdf":
                        errors.append(
                            _failure(
                                child,
                                FileStatus.IO_ERROR,
                                "Unable to read the input.",
                            )
                        )
                except (OSError, RuntimeError):
                    if child.suffix.casefold() == ".pdf":
                        errors.append(
                            _failure(
                                child,
                                FileStatus.IO_ERROR,
                                "Unable to read the input.",
                            )
                        )
            pending.extend(reversed(subdirectories))

    for path in inputs:
        try:
            if not is_supported_local_path(path):
                errors.append(
                    _failure(path, FileStatus.IO_ERROR, "Choose a local input path.")
                )
                continue
            if path.is_symlink() or path.is_junction():
                errors.append(
                    _failure(
                        path,
                        FileStatus.IO_ERROR,
                        "Linked folders are not scanned. Linked PDFs are not processed.",
                    )
                )
                continue
            mode = path.stat().st_mode
            if stat.S_ISDIR(mode):
                scan_directory(path)
            elif stat.S_ISREG(mode):
                if path.suffix.casefold() == ".pdf":
                    add_pdf(path)
                else:
                    errors.append(
                        _failure(
                            path, FileStatus.INVALID_PDF, "The input is not a PDF."
                        )
                    )
            else:
                errors.append(
                    _failure(path, FileStatus.INVALID_PDF, "The input is not a PDF.")
                )
        except (OSError, RuntimeError):
            errors.append(
                _failure(path, FileStatus.IO_ERROR, "Unable to read the input.")
            )

    return DiscoveryResult(entries=tuple(files), errors=tuple(errors))
