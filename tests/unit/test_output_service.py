"""Unit tests for safe output-file operations."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from pdf_unlocker.core import output_service


def test_temporary_output_is_created_in_destination_with_restricted_mode(
    tmp_path: Path,
) -> None:
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    temporary = output_service.create_temporary_output(output_directory)

    assert temporary.parent == output_directory
    assert temporary.name.startswith(".pdf-unlocker-")
    assert temporary.exists()
    if os.name == "posix":
        assert stat.S_IMODE(temporary.stat().st_mode) & 0o077 == 0

    output_service.cleanup_temporary_output(temporary)
    assert not temporary.exists()


def test_temporary_output_requires_existing_output_directory(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        output_service.create_temporary_output(tmp_path / "missing")


def test_validate_destination_rejects_source_alias(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")

    with pytest.raises(output_service.SourceDestinationAliasError):
        output_service.validate_destination(source, source)


def test_validate_destination_rejects_hard_link_alias(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    destination = tmp_path / "destination.pdf"
    source.write_bytes(b"source")
    try:
        os.link(source, destination)
    except OSError as error:
        pytest.skip(f"Hard links are unavailable: {error}")

    with pytest.raises(output_service.SourceDestinationAliasError):
        output_service.validate_destination(source, destination)


def test_validate_destination_rejects_destination_symlink(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    destination = tmp_path / "destination.pdf"

    try:
        destination.symlink_to(source)
    except OSError as error:
        pytest.skip(f"Symlink creation is unavailable: {error}")

    with pytest.raises(output_service.UnsafeDestinationError):
        output_service.validate_destination(source, destination)


def test_validate_destination_rejects_broken_symlink(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    destination = tmp_path / "destination.pdf"

    try:
        destination.symlink_to(tmp_path / "missing-target.pdf")
    except OSError as error:
        pytest.skip(f"Symlink creation is unavailable: {error}")

    with pytest.raises(output_service.UnsafeDestinationError):
        output_service.validate_destination(source, destination)


def test_publish_output_uses_hard_link_and_removes_temporary_file(
    tmp_path: Path,
) -> None:
    temporary = tmp_path / ".pdf-unlocker-temp"
    destination = tmp_path / "destination.pdf"
    temporary.write_bytes(b"complete output")

    output_service.publish_output(temporary, destination)

    assert destination.read_bytes() == b"complete output"
    assert not temporary.exists()


def test_publish_output_never_overwrites_existing_destination(
    tmp_path: Path,
) -> None:
    temporary = tmp_path / ".pdf-unlocker-temp"
    destination = tmp_path / "destination.pdf"
    temporary.write_bytes(b"new output")
    destination.write_bytes(b"existing output")

    with pytest.raises(FileExistsError):
        output_service.publish_output(temporary, destination)

    assert destination.read_bytes() == b"existing output"
    assert temporary.exists()


def test_publish_output_does_not_overwrite_concurrent_destination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    temporary = tmp_path / ".pdf-unlocker-temp"
    destination = tmp_path / "destination.pdf"
    temporary.write_bytes(b"new output")
    real_link = os.link

    def create_competing_file(
        source: str | os.PathLike[str],
        target: str | os.PathLike[str],
        *args: object,
        **kwargs: object,
    ) -> None:
        destination.write_bytes(b"concurrent output")
        real_link(source, target, *args, **kwargs)

    monkeypatch.setattr(output_service.os, "link", create_competing_file)

    with pytest.raises(FileExistsError):
        output_service.publish_output(temporary, destination)

    assert destination.read_bytes() == b"concurrent output"
    assert temporary.exists()


def test_publish_cleanup_failure_rolls_back_published_destination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    temporary = tmp_path / ".pdf-unlocker-temp"
    destination = tmp_path / "destination.pdf"
    temporary.write_bytes(b"complete output")
    original_unlink = Path.unlink

    def fail_temporary_unlink(
        path: Path,
        *,
        missing_ok: bool = False,
    ) -> None:
        if path == temporary:
            raise PermissionError("private temporary path")
        original_unlink(path, missing_ok=missing_ok)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail_temporary_unlink)
        with pytest.raises(output_service.TemporaryOutputCleanupError):
            output_service.publish_output(temporary, destination)

    assert not destination.exists()
    assert temporary.exists()
    output_service.cleanup_temporary_output(temporary)
