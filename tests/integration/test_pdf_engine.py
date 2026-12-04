"""End-to-end tests using programmatically generated PDFs."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pikepdf
import pytest

from pdf_unlocker.core import output_service, pdf_engine
from pdf_unlocker.core.pdf_engine import unlock_pdf
from pdf_unlocker.models import FileStatus


def _write_pdf(
    path: Path,
    *,
    password: str | None,
    revision: int = 6,
    aes: bool = True,
) -> None:
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        pdf.add_blank_page()
        encryption = (
            False
            if password is None
            else pikepdf.Encryption(
                owner="synthetic-owner",
                user=password,
                R=revision,
                aes=aes,
                metadata=revision >= 4,
            )
        )
        pdf.save(path, encryption=encryption)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _assert_unencrypted_output(path: Path, expected_pages: int = 2) -> None:
    with pikepdf.Pdf.open(path) as pdf:
        assert not pdf.is_encrypted
        assert len(pdf.pages) == expected_pages


def test_unlock_preserves_bookmark_attachment_metadata_and_form(tmp_path: Path) -> None:
    source = tmp_path / "with-features.pdf"
    output = tmp_path / "output"
    output.mkdir()
    title = "Synthetic PDF features"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page()
        with pdf.open_metadata() as metadata:
            metadata["dc:title"] = title
        with pdf.open_outline() as outline:
            outline.root.append(pikepdf.OutlineItem("First page", 0))
        pdf.attachments["sample.txt"] = b"synthetic attachment"
        field = pdf.make_indirect(
            pikepdf.Dictionary(
                Type=pikepdf.Name.Annot,
                Subtype=pikepdf.Name.Widget,
                FT=pikepdf.Name.Tx,
                T="Example field",
                V="Example value",
                Rect=pikepdf.Array([20, 20, 120, 40]),
                P=page.obj,
            )
        )
        page.obj.Annots = pikepdf.Array([field])
        pdf.Root.AcroForm = pikepdf.Dictionary(Fields=pikepdf.Array([field]))
        pdf.save(
            source,
            encryption=pikepdf.Encryption(owner="owner", user="example", R=6),
        )
    original = _sha256(source)

    result = unlock_pdf(source, output, ("example",))

    assert result.status is FileStatus.UNLOCKED
    assert result.destination is not None
    assert _sha256(source) == original
    with pikepdf.Pdf.open(result.destination) as pdf:
        assert not pdf.is_encrypted
        assert len(pdf.pages) == 1
        with pdf.open_metadata() as metadata:
            assert metadata["dc:title"] == title
        with pdf.open_outline() as outline:
            assert outline.root[0].title == "First page"
            assert outline.root[0].destination[0].objgen == pdf.pages[0].obj.objgen
        assert (
            pdf.attachments["sample.txt"].get_file().read_bytes()
            == b"synthetic attachment"
        )
        field = pdf.Root.AcroForm.Fields[0]
        assert str(field.T) == "Example field"
        assert str(field.V) == "Example value"
        assert pdf.pages[0].obj.Annots[0].objgen == field.objgen


def test_cleanup_warning_preserves_successful_output(
    tmp_path: Path, monkeypatch
) -> None:
    source = tmp_path / "source.pdf"
    _write_pdf(source, password="example")
    output = tmp_path / "output"
    output.mkdir()

    staged = []

    def fail_cleanup(temporary):
        staged.append(temporary)
        raise OSError("private filesystem error")

    with monkeypatch.context() as patch:
        patch.setattr(output_service, "cleanup_temporary_output", fail_cleanup)
        result = unlock_pdf(source, output, ("example",))

    assert result.status is FileStatus.UNLOCKED
    assert result.warning == "Unable to remove the temporary output file."
    assert result.destination == output / source.name
    _assert_unencrypted_output(result.destination)
    assert len(list(output.glob(".pdf-unlocker-*/output.tmp"))) == 1
    output_service.cleanup_temporary_output(staged[0])


@pytest.mark.parametrize(
    ("revision", "aes"),
    [(2, False), (3, False), (4, True), (6, True)],
)
def test_supported_encryption_revisions_unlock_without_mutating_source(
    tmp_path: Path,
    revision: int,
    aes: bool,
) -> None:
    source = tmp_path / f"encrypted-r{revision}.pdf"
    password = "synthetic-passphrase"
    _write_pdf(source, password=password, revision=revision, aes=aes)
    original_hash = _sha256(source)
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    result = unlock_pdf(source, output_directory, (password,))

    destination = output_directory / source.name
    assert result.status is FileStatus.UNLOCKED
    assert result.destination == destination
    assert result.attempts == 1
    _assert_unencrypted_output(destination)
    assert _sha256(source) == original_hash
    assert list(output_directory.iterdir()) == [destination]


def test_passwords_are_tried_in_order_and_stop_at_first_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "encrypted.pdf"
    correct_password = "synthetic-correct"
    _write_pdf(source, password=correct_password)
    original_hash = _sha256(source)
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    real_open = pdf_engine._open_pdf
    calls: list[tuple[Path, str]] = []

    def tracked_open(path: Path, password: str) -> pikepdf.Pdf:
        calls.append((path, password))
        return real_open(path, password)

    monkeypatch.setattr(pdf_engine, "_open_pdf", tracked_open)

    result = unlock_pdf(
        source,
        output_directory,
        ("synthetic-wrong", correct_password, "synthetic-wrong", "unused"),
    )

    assert calls[:3] == [
        (calls[0][0], ""),
        (calls[0][0], "synthetic-wrong"),
        (calls[0][0], correct_password),
    ]
    assert len(calls) == 4
    assert not isinstance(calls[0][0], Path)
    assert all(call[0] is calls[0][0] for call in calls[:3])
    assert calls[3][0] is not calls[0][0]
    assert calls[3][1] == ""
    assert result.status is FileStatus.UNLOCKED
    assert result.attempts == 2
    assert all(
        value not in repr(result) for value in ("synthetic-wrong", correct_password)
    )
    _assert_unencrypted_output(output_directory / source.name)
    assert _sha256(source) == original_hash


@pytest.mark.parametrize("password", ["", "  whitespace password  ", "pässword-雪"])
def test_empty_unicode_and_whitespace_passwords_are_preserved(
    tmp_path: Path,
    password: str,
) -> None:
    source = tmp_path / "encrypted.pdf"
    _write_pdf(source, password=password)
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    result = unlock_pdf(source, output_directory, (password,))

    assert result.status is FileStatus.UNLOCKED
    assert result.attempts == 1
    _assert_unencrypted_output(output_directory / source.name)


def test_unencrypted_input_is_skipped_without_output(
    tmp_path: Path,
) -> None:
    source = tmp_path / "plain.pdf"
    _write_pdf(source, password=None)
    original_hash = _sha256(source)
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    result = unlock_pdf(source, output_directory, ("unused",))

    assert result.status is FileStatus.ALREADY_UNLOCKED
    assert result.attempts == 0
    assert result.destination is None
    assert _sha256(source) == original_hash
    assert list(output_directory.iterdir()) == []


@pytest.mark.parametrize(
    "contents",
    [
        b"",
        b"not a PDF",
        b"%PDF-1.7\n\x00\xff\x00",
        b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\n",
    ],
    ids=("empty", "plain-text", "binary", "truncated-object"),
)
def test_corrupt_pdf_returns_safe_invalid_result(
    tmp_path: Path,
    contents: bytes,
) -> None:
    source = tmp_path / "corrupt.pdf"
    source.write_bytes(contents)
    original_hash = _sha256(source)
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    password = "synthetic-password"

    result = unlock_pdf(source, output_directory, (password,))

    assert result.status is FileStatus.INVALID_PDF
    assert password not in repr(result)
    assert password not in (result.error or "")
    assert result.error == "The PDF is invalid or could not be parsed."
    assert _sha256(source) == original_hash
    assert list(output_directory.iterdir()) == []


def test_wrong_passwords_return_safe_failure_and_leave_no_output(
    tmp_path: Path,
) -> None:
    source = tmp_path / "encrypted.pdf"
    _write_pdf(source, password="synthetic-correct")
    original_hash = _sha256(source)
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    wrong_password = "synthetic-wrong"

    result = unlock_pdf(
        source,
        output_directory,
        (wrong_password, wrong_password, "another-wrong"),
    )

    assert result.status is FileStatus.WRONG_PASSWORD
    assert result.attempts == 2
    assert wrong_password not in repr(result)
    assert wrong_password not in (result.error or "")
    assert _sha256(source) == original_hash
    assert list(output_directory.iterdir()) == []


def test_existing_destination_is_preserved(
    tmp_path: Path,
) -> None:
    source = tmp_path / "encrypted.pdf"
    _write_pdf(source, password="synthetic-password")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    destination = output_directory / source.name
    destination.write_bytes(b"pre-existing user data")

    result = unlock_pdf(source, output_directory, ("synthetic-password",))

    assert result.status is FileStatus.OUTPUT_EXISTS
    assert result.attempts == 0
    assert destination.read_bytes() == b"pre-existing user data"
    assert list(output_directory.iterdir()) == [destination]


def test_source_destination_alias_is_rejected_without_writing(
    tmp_path: Path,
) -> None:
    source = tmp_path / "encrypted.pdf"
    _write_pdf(source, password="synthetic-password")
    original_hash = _sha256(source)

    result = unlock_pdf(source, tmp_path, ("synthetic-password",))

    assert result.status is FileStatus.NAME_COLLISION
    assert result.destination is None
    assert result.attempts == 0
    assert _sha256(source) == original_hash


def test_write_failure_cleans_temp_file_and_hides_provider_message(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "encrypted.pdf"
    _write_pdf(source, password="synthetic-password")
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    def fail_save(*_args: object, **_kwargs: object) -> None:
        raise OSError("synthetic private output path")

    monkeypatch.setattr(pikepdf.Pdf, "save", fail_save)

    result = unlock_pdf(source, output_directory, ("synthetic-password",))

    assert result.status is FileStatus.IO_ERROR
    assert "synthetic private output path" not in (result.error or "")
    assert list(output_directory.iterdir()) == []


def test_verification_failure_never_publishes_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "encrypted.pdf"
    _write_pdf(source, password="synthetic-password")
    original_hash = _sha256(source)
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    def fail_verification(_output: Path, _page_count: int) -> None:
        raise pdf_engine.OutputVerificationError("synthetic private verification error")

    monkeypatch.setattr(pdf_engine, "_verify_output", fail_verification)

    result = unlock_pdf(source, output_directory, ("synthetic-password",))

    assert result.status is FileStatus.VERIFICATION_FAILED
    assert "synthetic private verification error" not in (result.error or "")
    assert _sha256(source) == original_hash
    assert list(output_directory.iterdir()) == []


def test_destination_race_does_not_overwrite_or_leave_temp_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "encrypted.pdf"
    _write_pdf(source, password="synthetic-password")
    original_hash = _sha256(source)
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    destination = output_directory / source.name
    real_link = os.link

    def create_competing_file(
        source_path: str | os.PathLike[str],
        target_path: str | os.PathLike[str],
        *args: object,
        **kwargs: object,
    ) -> None:
        destination.write_bytes(b"concurrent output")
        real_link(source_path, target_path, *args, **kwargs)

    monkeypatch.setattr(output_service.os, "link", create_competing_file)

    result = unlock_pdf(source, output_directory, ("synthetic-password",))

    assert result.status is FileStatus.OUTPUT_EXISTS
    assert destination.read_bytes() == b"concurrent output"
    assert _sha256(source) == original_hash
    assert list(output_directory.iterdir()) == [destination]
