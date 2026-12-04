"""Tests for deterministic, Qt-independent PDF discovery."""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from pdf_unlocker.core import discovery
from pdf_unlocker.models import FileStatus


@pytest.mark.skipif(sys.platform != "win32", reason="Windows directory junctions")
def test_discovery_does_not_follow_junctions(tmp_path: Path) -> None:
    selected = tmp_path / "selected"
    outside = tmp_path / "outside"
    selected.mkdir()
    outside.mkdir()
    local = selected / "local.pdf"
    local.touch()
    (outside / "outside.pdf").touch()
    external_link = selected / "external"
    cycle = selected / "cycle"
    try:
        for link, target in ((external_link, outside), (cycle, selected)):
            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-Command",
                    "New-Item -ErrorAction Stop -ItemType Junction "
                    "-Path $env:PDF_TEST_LINK -Target $env:PDF_TEST_TARGET | Out-Null",
                ],
                env=dict(
                    os.environ, PDF_TEST_LINK=str(link), PDF_TEST_TARGET=str(target)
                ),
                check=True,
                timeout=15,
            )
        assert discovery.discover_pdfs((selected,), recursive=True).files == (local,)
        direct = discovery.discover_pdfs((external_link, cycle), recursive=True)
        assert direct.files == ()
        assert [error.source for error in direct.errors] == [external_link, cycle]
    finally:
        for link in (external_link, cycle):
            if link.is_junction():
                link.rmdir()


def test_discovery_handles_mixed_inputs_and_optional_recursion(
    tmp_path: Path,
) -> None:
    directory = tmp_path / "input folder"
    nested = directory / "nested"
    nested.mkdir(parents=True)
    top_pdf = directory / "top.PDF"
    nested_pdf = nested / "nested.pdf"
    standalone_pdf = tmp_path / "standalone.pdf"
    (directory / "notes.txt").write_text("not a PDF", encoding="utf-8")
    top_pdf.write_bytes(b"top")
    nested_pdf.write_bytes(b"nested")
    standalone_pdf.write_bytes(b"standalone")

    flat = discovery.discover_pdfs((directory, standalone_pdf, directory))
    recursive = discovery.discover_pdfs(
        (directory, standalone_pdf),
        recursive=True,
    )

    assert flat.files == (top_pdf, standalone_pdf)
    assert flat.errors == ()
    assert recursive.files == (top_pdf, nested_pdf, standalone_pdf)
    assert recursive.errors == ()


def test_discovery_supports_unicode_hebrew_and_space_paths(
    tmp_path: Path,
) -> None:
    filename = "שלום עם spaces.PdF"
    source = tmp_path / filename
    source.write_bytes(b"pdf")

    result = discovery.discover_pdfs((source,))

    assert result.files == (source,)
    assert result.errors == ()


def test_discovery_rejects_file_symlinks_and_skips_directory_symlinks(
    tmp_path: Path,
) -> None:
    directory = tmp_path / "input"
    directory.mkdir()
    source = directory / "source.pdf"
    source.write_bytes(b"pdf")
    alias = directory / "alias.PDF"
    loop = directory / "loop"
    try:
        alias.symlink_to(source)
        loop.symlink_to(directory, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"Symlink creation is unavailable: {error}")

    result = discovery.discover_pdfs((directory,), recursive=True)

    assert len(result.files) == 1
    assert result.files == (source,)
    assert [error.source for error in result.errors] == [alias]
    assert result.errors[0].status is FileStatus.IO_ERROR


def test_selected_directory_symlink_is_reported_without_traversal(
    tmp_path: Path,
) -> None:
    directory = tmp_path / "input"
    directory.mkdir()
    (directory / "source.pdf").write_bytes(b"pdf")
    alias = tmp_path / "input-link"
    try:
        alias.symlink_to(directory, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"Symlink creation is unavailable: {error}")

    result = discovery.discover_pdfs((alias,), recursive=True)

    assert result.files == ()
    assert len(result.errors) == 1
    assert result.errors[0].source == alias
    assert result.errors[0].status is FileStatus.IO_ERROR
    assert "input-link" not in (result.errors[0].error or "")


def test_discovery_reports_invalid_and_missing_inputs_independently(
    tmp_path: Path,
) -> None:
    text_file = tmp_path / "notes.txt"
    missing_pdf = tmp_path / "missing.pdf"
    valid_pdf = tmp_path / "valid.pdf"
    text_file.write_text("not a PDF", encoding="utf-8")
    valid_pdf.write_bytes(b"pdf")

    result = discovery.discover_pdfs((text_file, missing_pdf, valid_pdf))

    assert result.files == (valid_pdf,)
    assert [error.status for error in result.errors] == [
        FileStatus.INVALID_PDF,
        FileStatus.IO_ERROR,
    ]
    assert all(
        str(path) not in (error.error or "")
        for path, error in zip((text_file, missing_pdf), result.errors, strict=True)
    )


def test_selected_input_stat_failure_is_reported_as_io_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    directory = tmp_path / "inaccessible"
    directory.mkdir()
    original_stat = Path.stat

    def fail_stat(path: Path, *, follow_symlinks: bool = True):
        if path == directory:
            raise PermissionError("private path")
        return original_stat(path, follow_symlinks=follow_symlinks)

    monkeypatch.setattr(Path, "stat", fail_stat)

    result = discovery.discover_pdfs((directory,))

    assert result.files == ()
    assert len(result.errors) == 1
    assert result.errors[0].status is FileStatus.IO_ERROR
    assert result.errors[0].error == "Unable to read the input."


def test_duplicate_identity_falls_back_when_filesystem_has_no_inode(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"pdf")
    original_stat = Path.stat

    def zero_inode(path: Path, *, follow_symlinks: bool = True) -> SimpleNamespace:
        details = original_stat(path, follow_symlinks=follow_symlinks)
        return SimpleNamespace(
            st_dev=details.st_dev,
            st_ino=0,
            st_mode=details.st_mode,
        )

    monkeypatch.setattr(Path, "stat", zero_inode)

    result = discovery.discover_pdfs((source, source))

    assert result.files == (source,)
    assert result.errors == ()


def test_file_disappearing_during_discovery_is_reported_as_io_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"pdf")
    original_is_file = Path.is_file

    def disappears(path: Path) -> bool:
        if path == source:
            return False
        return original_is_file(path)

    monkeypatch.setattr(Path, "is_file", disappears)

    result = discovery.discover_pdfs((source,))

    assert result.files == ()
    assert len(result.errors) == 1
    assert result.errors[0].status is FileStatus.IO_ERROR


def test_identity_resolution_failure_is_reported_as_io_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"pdf")
    original_resolve = Path.resolve

    def fail_identity(path: Path, *, strict: bool = False) -> Path:
        if path == source:
            raise PermissionError("private path")
        return original_resolve(path, strict=strict)

    monkeypatch.setattr(Path, "resolve", fail_identity)

    result = discovery.discover_pdfs((source,))

    assert result.files == ()
    assert len(result.errors) == 1
    assert result.errors[0].status is FileStatus.IO_ERROR
    assert "private path" not in (result.errors[0].error or "")


def test_broken_pdf_symlink_is_reported_and_other_files_are_kept(
    tmp_path: Path,
) -> None:
    directory = tmp_path / "input"
    directory.mkdir()
    broken_link = directory / "broken.pdf"
    source = directory / "valid.pdf"
    source.write_bytes(b"pdf")
    try:
        broken_link.symlink_to(tmp_path / "missing.pdf")
    except OSError as error:
        pytest.skip(f"Symlink creation is unavailable: {error}")

    result = discovery.discover_pdfs((directory,))

    assert result.files == (source,)
    assert len(result.errors) == 1
    assert result.errors[0].source == broken_link
    assert result.errors[0].status is FileStatus.IO_ERROR


def test_unreadable_pdf_entry_does_not_hide_sibling_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    directory = tmp_path / "input"
    directory.mkdir()
    unreadable = directory / "unreadable.pdf"
    valid = directory / "valid.pdf"
    unreadable.write_bytes(b"pdf")
    valid.write_bytes(b"pdf")
    original_is_file = Path.is_file

    def fail_one_file(path: Path) -> bool:
        if path == unreadable:
            raise PermissionError("private path")
        return original_is_file(path)

    monkeypatch.setattr(Path, "is_file", fail_one_file)

    result = discovery.discover_pdfs((directory,))

    assert result.files == (valid,)
    assert len(result.errors) == 1
    assert result.errors[0].source == unreadable
    assert result.errors[0].status is FileStatus.IO_ERROR


def test_directory_read_failure_does_not_hide_other_inputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unreadable = tmp_path / "unreadable"
    readable = tmp_path / "readable"
    unreadable.mkdir()
    readable.mkdir()
    source = readable / "source.pdf"
    source.write_bytes(b"pdf")
    original_iterdir = Path.iterdir

    def fail_one_directory(path: Path):
        if path == unreadable:
            raise PermissionError("private path")
        return original_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", fail_one_directory)

    result = discovery.discover_pdfs((unreadable, readable), recursive=True)

    assert result.files == (source,)
    assert len(result.errors) == 1
    assert result.errors[0].source == unreadable
    assert result.errors[0].status is FileStatus.IO_ERROR
    assert "private path" not in (result.errors[0].error or "")
