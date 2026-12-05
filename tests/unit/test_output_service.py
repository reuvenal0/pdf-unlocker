"""Unit tests for safe output-file operations."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from pdf_unlocker.core import output_service, windows_staging


def test_temporary_output_is_created_in_destination_with_restricted_mode(
    tmp_path: Path,
) -> None:
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    temporary = output_service.create_temporary_output(output_directory)

    assert temporary.path.parent.parent == output_directory
    assert temporary.path.parent.name.startswith(".pdf-unlocker-")
    assert temporary.path.exists()
    if os.name == "posix":
        assert stat.S_IMODE(temporary.path.stat().st_mode) & 0o077 == 0
        assert stat.S_IMODE(temporary.path.parent.stat().st_mode) == 0o700

    output_service.cleanup_temporary_output(temporary)
    assert not temporary.path.parent.exists()


def test_temporary_output_requires_existing_output_directory(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        output_service.create_temporary_output(tmp_path / "missing")


def test_windows_staging_rejects_non_windows_platform(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stage = tmp_path / "stage"
    with monkeypatch.context() as patch:
        patch.setattr(sys, "platform", "linux")
        with pytest.raises(OSError, match="Windows staging requires Windows"):
            with windows_staging.create_private_directory(tmp_path, stage):
                pytest.fail("Windows staging opened on Linux")

    assert not stage.exists()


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


@pytest.mark.parametrize(
    ("resolution_failure", "expected_error"),
    [
        ("source", OSError),
        ("destination", output_service.UnsafeDestinationError),
    ],
)
def test_validate_destination_handles_resolution_loops(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    resolution_failure: str,
    expected_error: type[Exception],
) -> None:
    source = tmp_path / "source.pdf"
    destination = tmp_path / "destination.pdf"
    source.write_bytes(b"source")
    original_resolve = Path.resolve

    def fail_resolution(path: Path, *, strict: bool = False) -> Path:
        selected_path = source if resolution_failure == "source" else destination
        if path == selected_path:
            raise RuntimeError("private path")
        return original_resolve(path, strict=strict)

    monkeypatch.setattr(Path, "resolve", fail_resolution)

    with pytest.raises(expected_error):
        output_service.validate_destination(source, destination)


def test_publish_output_uses_hard_link_and_leaves_cleanup_to_caller(
    tmp_path: Path,
) -> None:
    temporary = output_service.create_temporary_output(tmp_path)
    destination = tmp_path / "destination.pdf"
    try:
        temporary.stream.write(b"complete output")
        temporary.stream.flush()
        output_service.publish_output(temporary, destination)
        assert destination.read_bytes() == b"complete output"
        assert temporary.path.samefile(destination)
    finally:
        output_service.cleanup_temporary_output(temporary)
    assert destination.read_bytes() == b"complete output"


@pytest.mark.parametrize("concurrent", [False, True])
def test_publish_output_preserves_existing_destination(
    tmp_path, monkeypatch, concurrent
):
    temporary = output_service.create_temporary_output(tmp_path)
    destination = tmp_path / "destination.pdf"
    real_link = os.link

    def create_competing_file(*args, **kwargs):
        destination.write_bytes(b"existing output")
        real_link(*args, **kwargs)

    if concurrent:
        monkeypatch.setattr(output_service.os, "link", create_competing_file)
    else:
        destination.write_bytes(b"existing output")
    try:
        with pytest.raises(FileExistsError):
            output_service.publish_output(temporary, destination)
        assert destination.read_bytes() == b"existing output"
        assert temporary.path.exists()
    finally:
        output_service.cleanup_temporary_output(temporary)


def test_initialization_failure_removes_private_stage(tmp_path, monkeypatch):
    def fail_open(*_args, **_kwargs):
        raise PermissionError("private open failure")

    if os.name == "nt":
        monkeypatch.setattr(Path, "open", fail_open)
    else:
        monkeypatch.setattr(os, "fdopen", fail_open)
    with pytest.raises(PermissionError, match="private open failure"):
        output_service.create_temporary_output(tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.skipif(os.name != "nt", reason="Windows stage DACL")
def test_windows_stage_does_not_inherit_output_directory_acl(tmp_path):
    staged = output_service.create_temporary_output(tmp_path)
    try:
        directory = str(staged.path.parent)
        result = subprocess.run(
            ["icacls.exe", directory],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        assert "(I)" not in result.stdout
        assert "(OI)(CI)(F)" in result.stdout
        owner_rights = subprocess.run(
            ["icacls.exe", directory, "/findsid", "*S-1-3-4"],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        assert directory in owner_rights.stdout
    finally:
        output_service.cleanup_temporary_output(staged)


@pytest.mark.skipif(os.name != "posix", reason="POSIX directory descriptors")
def test_publication_uses_open_staging_directory_after_rename(tmp_path):
    staged = output_service.create_temporary_output(tmp_path)
    original_directory = staged.path.parent
    moved_directory = original_directory.with_name("moved-stage")
    destination = tmp_path / "destination.pdf"
    try:
        staged.stream.write(b"verified content")
        staged.stream.flush()
        original_directory.rename(moved_directory)
        try:
            output_service.publish_output(staged, destination)
            assert destination.read_bytes() == b"verified content"
        finally:
            moved_directory.rename(original_directory)
    finally:
        output_service.cleanup_temporary_output(staged)
