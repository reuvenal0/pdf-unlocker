"""Deterministic, Qt-independent input-file discovery."""

from __future__ import annotations

import os
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from pdf_unlocker.models import FileStatus, ProcessingResult


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    """PDF inputs and independent errors encountered while discovering them."""

    files: tuple[Path, ...]
    errors: tuple[ProcessingResult, ...]


def _failure(path: Path, status: FileStatus, message: str) -> ProcessingResult:
    return ProcessingResult(
        source=path,
        destination=None,
        status=status,
        error=message,
    )


def _identity(path: Path) -> tuple[int, int] | str:
    resolved = path.resolve(strict=True)
    details = resolved.stat()
    if details.st_ino:
        return details.st_dev, details.st_ino
    return os.path.normcase(str(resolved))


def discover_pdfs(
    inputs: Iterable[Path],
    *,
    recursive: bool = False,
) -> DiscoveryResult:
    """Discover unique PDF files in input order without following directory links."""
    files: list[Path] = []
    errors: list[ProcessingResult] = []
    identities: set[tuple[int, int] | str] = set()

    def add_pdf(path: Path) -> None:
        if path.suffix.casefold() != ".pdf":
            return
        try:
            if not path.is_file():
                errors.append(
                    _failure(path, FileStatus.IO_ERROR, "Unable to read the input.")
                )
                return
            identity = _identity(path)
        except (OSError, RuntimeError):
            errors.append(
                _failure(path, FileStatus.IO_ERROR, "Unable to read the input.")
            )
            return
        if identity not in identities:
            identities.add(identity)
            files.append(path)

    def scan_directory(root: Path) -> None:
        pending = [root]
        while pending:
            directory = pending.pop()
            try:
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
                    if child.is_symlink():
                        if child.is_dir():
                            continue
                        if child.is_file():
                            add_pdf(child)
                        elif child.suffix.casefold() == ".pdf":
                            errors.append(
                                _failure(
                                    child,
                                    FileStatus.IO_ERROR,
                                    "Unable to read the input.",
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
            is_symlink = path.is_symlink()
            mode = path.stat().st_mode
            if is_symlink and stat.S_ISDIR(mode):
                errors.append(
                    _failure(
                        path,
                        FileStatus.IO_ERROR,
                        "Symbolic-link folders are not scanned.",
                    )
                )
            elif stat.S_ISDIR(mode):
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

    return DiscoveryResult(files=tuple(files), errors=tuple(errors))
