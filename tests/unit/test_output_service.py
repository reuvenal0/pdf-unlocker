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
    temporary = tmp_path / ".pdf-unlocker-temp"
    destination = tmp_path / "destination.pdf"
    temporary.write_bytes(b"complete output")

    output_service.publish_output(temporary, destination)

    assert destination.read_bytes() == b"complete output"
    assert temporary.samefile(destination)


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


def test_cleanup_failure_never_unlinks_published_destination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    temporary = tmp_path / ".pdf-unlocker-temp"
    destination = tmp_path / "destination.pdf"
    temporary.write_bytes(b"complete output")
    original_unlink = Path.unlink

    unlinks: list[Path] = []

    def fail_temporary_unlink(
        path: Path,
        *,
        missing_ok: bool = False,
    ) -> None:
        unlinks.append(path)
        if path == temporary:
            raise PermissionError("private temporary path")
        original_unlink(path, missing_ok=missing_ok)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail_temporary_unlink)
        output_service.publish_output(temporary, destination)
        with pytest.raises(PermissionError):
            output_service.cleanup_temporary_output(temporary)

    assert unlinks == [temporary]
    assert destination.read_bytes() == b"complete output"
    assert temporary.exists()
    output_service.cleanup_temporary_output(temporary)


def test_temporary_output_is_removed_when_descriptor_close_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_mkstemp = output_service.tempfile.mkstemp
    real_close = os.close
    temporary_paths: list[Path] = []

    def track_mkstemp(*args: object, **kwargs: object) -> tuple[int, str]:
        descriptor, name = real_mkstemp(*args, **kwargs)
        temporary_paths.append(Path(name))
        return descriptor, name

    def close_then_fail(descriptor: int) -> None:
        real_close(descriptor)
        raise OSError("private close error")

    monkeypatch.setattr(output_service.tempfile, "mkstemp", track_mkstemp)
    monkeypatch.setattr(output_service.os, "close", close_then_fail)

    with pytest.raises(OSError, match="private close error"):
        output_service.create_temporary_output(tmp_path)

    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()
