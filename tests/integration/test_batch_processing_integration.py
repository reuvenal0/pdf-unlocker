"""End-to-end tests for real-pikepdf batch processing."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pikepdf

from pdf_unlocker.core.batch_processor import process_batch
from pdf_unlocker.models import FileStatus


def _write_encrypted_pdf(path: Path, password: str) -> None:
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        pdf.save(
            path,
            encryption=pikepdf.Encryption(
                owner="synthetic-owner",
                user=password,
                R=6,
            ),
        )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_batch_unlocks_duplicate_named_files_without_overwriting(
    tmp_path: Path,
) -> None:
    first_directory = tmp_path / "first input"
    second_directory = tmp_path / "second input"
    output_directory = tmp_path / "output"
    first_directory.mkdir()
    second_directory.mkdir()
    output_directory.mkdir()
    first_source = first_directory / "report.pdf"
    second_source = second_directory / "report.pdf"
    password = "batch secret"
    _write_encrypted_pdf(first_source, password)
    _write_encrypted_pdf(second_source, password)
    first_hash = _sha256(first_source)
    second_hash = _sha256(second_source)
    existing_destination = output_directory / "report.pdf"
    existing_destination.write_bytes(b"existing destination")

    summary = process_batch(
        (first_directory, second_directory, first_directory),
        output_directory,
        ("wrong password", password),
    )

    expected_destinations = (
        output_directory / "report (2).pdf",
        output_directory / "report (3).pdf",
    )
    assert [result.status for result in summary.results] == [
        FileStatus.UNLOCKED,
        FileStatus.UNLOCKED,
    ]
    assert [result.destination for result in summary.results] == list(
        expected_destinations
    )
    assert summary.total == summary.unlocked == 2
    assert summary.failed == summary.cancelled == 0
    assert existing_destination.read_bytes() == b"existing destination"
    assert _sha256(first_source) == first_hash
    assert _sha256(second_source) == second_hash
    assert all(
        password not in repr(summary) for password in ("wrong password", password)
    )

    for destination in expected_destinations:
        with pikepdf.Pdf.open(destination) as pdf:
            assert not pdf.is_encrypted
            assert len(pdf.pages) == 1


def test_missing_output_directory_returns_a_per_file_io_result(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.pdf"
    password = "known-password"
    _write_encrypted_pdf(source, password)
    original_hash = _sha256(source)
    output_directory = tmp_path / "missing-output"

    summary = process_batch((source,), output_directory, (password,))

    assert summary.total == summary.failed == 1
    assert summary.results[0].status is FileStatus.IO_ERROR
    assert summary.results[0].destination is None
    assert not output_directory.exists()
    assert _sha256(source) == original_hash


def test_skipped_pdf_does_not_consume_an_available_name(tmp_path: Path) -> None:
    first = tmp_path / "report.pdf"
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        pdf.save(first)
    other = tmp_path / "other"
    other.mkdir()
    second = other / first.name
    _write_encrypted_pdf(second, "known")
    output = tmp_path / "output"
    output.mkdir()

    summary = process_batch((first, second), output, ("known",))

    assert [result.status for result in summary.results] == [
        FileStatus.ALREADY_UNLOCKED,
        FileStatus.UNLOCKED,
    ]
    assert summary.results[1].destination == output / first.name


def test_batch_checks_identity_of_opened_file(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    replacement = tmp_path / "replacement.pdf"
    output = tmp_path / "output"
    output.mkdir()
    _write_encrypted_pdf(source, "known")
    _write_encrypted_pdf(replacement, "known")

    def replace_before_open(path: Path) -> None:
        replacement.replace(path)

    summary = process_batch(
        (source,), output, ("known",), file_started_callback=replace_before_open
    )
    assert summary.results[0].status is FileStatus.IO_ERROR
    assert "changed" in (summary.results[0].error or "")
    assert not list(output.iterdir())
