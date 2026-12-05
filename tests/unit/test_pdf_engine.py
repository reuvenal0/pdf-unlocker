"""Contract and unit tests for the PDF engine."""

from __future__ import annotations

import inspect
import os
import subprocess
import sys
from pathlib import Path
from typing import BinaryIO, get_type_hints

import pikepdf
import pytest

from pdf_unlocker.core import pdf_engine
from pdf_unlocker.core.cancellation import CancellationToken
from pdf_unlocker.core.pdf_engine import unlock_pdf
from pdf_unlocker.models import FileStatus, ProcessingResult


def test_unlock_pdf_has_declared_engine_interface() -> None:
    signature = inspect.signature(unlock_pdf)
    parameters = signature.parameters
    hints = get_type_hints(unlock_pdf)

    assert tuple(parameters) == (
        "source",
        "output_directory",
        "passwords",
        "destination",
        "cancellation_token",
        "expected_source",
    )
    assert tuple(hints[name] for name in parameters) == (
        Path,
        Path,
        tuple[str, ...],
        Path | None,
        CancellationToken | None,
        pdf_engine.DiscoveredFile | None,
    )
    assert all(
        parameters[name].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
        for name in ("source", "output_directory", "passwords")
    )
    assert parameters["destination"].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["cancellation_token"].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["destination"].default is None
    assert parameters["cancellation_token"].default is None
    assert all(
        parameters[name].default is inspect.Parameter.empty
        for name in ("source", "output_directory", "passwords")
    )
    assert hints["return"] is ProcessingResult


def test_engine_import_does_not_require_gui_or_pdf_libraries() -> None:
    import_guard = """
import builtins

real_import = builtins.__import__

def guarded_import(name, *args, **kwargs):
    if name.partition(".")[0] in {"PySide6", "pikepdf"}:
        raise AssertionError(f"Unexpected optional import: {name}")
    return real_import(name, *args, **kwargs)

builtins.__import__ = guarded_import
from pdf_unlocker.core.pdf_engine import unlock_pdf
assert callable(unlock_pdf)
"""
    result = subprocess.run(
        [sys.executable, "-c", import_guard],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0
    assert "Unexpected optional import" not in result.stderr


class FakePdf:
    def __init__(
        self,
        *,
        is_encrypted: bool,
        save_error: Exception | None = None,
        page_count: int = 1,
    ) -> None:
        self.is_encrypted = is_encrypted
        self.closed = False
        self.save_error = save_error
        self.saved_encryption: bool | None = None
        self.pages = [object() for _ in range(page_count)]

    def close(self) -> None:
        self.closed = True

    def save(self, filename: BinaryIO, *, encryption: bool) -> None:
        self.saved_encryption = encryption
        if self.save_error is not None:
            raise self.save_error
        filename.write(b"decrypted PDF content")

    def __enter__(self) -> FakePdf:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def test_authentication_preserves_passwords_and_stops_after_first_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    password = "  pässword  "
    calls: list[str] = []
    authenticated_pdf = FakePdf(is_encrypted=True)

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        if password in ("", "incorrect"):
            raise pikepdf.PasswordError("authentication failed")
        if password == "later":
            pytest.fail("Authentication continued after success")
        return authenticated_pdf

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(
        source,
        ("incorrect", password, "incorrect", "later"),
    )

    assert calls == ["", "incorrect", password]
    assert outcome.attempts == 2
    assert outcome.pdf is authenticated_pdf
    assert outcome.result is None
    authenticated_pdf.close()


def test_empty_password_is_an_explicit_authentication_attempt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    calls: list[str] = []
    probe_pdf = FakePdf(is_encrypted=True)
    authenticated_pdf = FakePdf(is_encrypted=True)

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        return probe_pdf if len(calls) == 1 else authenticated_pdf

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(source, ("",))

    assert calls == ["", ""]
    assert outcome.attempts == 1
    assert probe_pdf.closed
    assert outcome.pdf is authenticated_pdf
    assert outcome.result is None
    authenticated_pdf.close()


def test_empty_password_sequence_makes_no_candidate_attempts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        raise pikepdf.PasswordError("authentication failed")

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(tmp_path / "source.pdf", ())

    assert calls == [""]
    assert outcome.attempts == 0
    assert outcome.result is not None
    assert outcome.result.status is FileStatus.WRONG_PASSWORD


def test_candidate_io_error_stops_later_passwords(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        if password == "":
            raise pikepdf.PasswordError("authentication failed")
        if password == "first":
            raise OSError("private input path")
        pytest.fail("Authentication continued after an I/O failure")

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(
        tmp_path / "source.pdf",
        ("first", "second"),
    )

    assert calls == ["", "first"]
    assert outcome.attempts == 1
    assert outcome.result is not None
    assert outcome.result.status is FileStatus.IO_ERROR
    assert "private input path" not in (outcome.result.error or "")


def test_unencrypted_pdf_skips_authentication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    calls: list[str] = []
    pdf = FakePdf(is_encrypted=False)

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        return pdf

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(source, ("unused",))

    assert calls == [""]
    assert pdf.closed
    assert outcome.pdf is None
    assert outcome.attempts == 0
    assert outcome.result is not None
    assert outcome.result.status is FileStatus.ALREADY_UNLOCKED


def test_candidate_opening_unencrypted_pdf_returns_already_unlocked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe_pdf = FakePdf(is_encrypted=True)
    opened_pdf = FakePdf(is_encrypted=False)
    calls: list[str] = []

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        return probe_pdf if len(calls) == 1 else opened_pdf

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(tmp_path / "source.pdf", ("candidate",))

    assert calls == ["", "candidate"]
    assert probe_pdf.closed
    assert opened_pdf.closed
    assert outcome.pdf is None
    assert outcome.attempts == 1
    assert outcome.result is not None
    assert outcome.result.status is FileStatus.ALREADY_UNLOCKED


def test_wrong_passwords_are_deduplicated_and_never_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    candidate = "private candidate"
    calls: list[str] = []

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        raise pikepdf.PasswordError("raw provider error")

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(source, (candidate, candidate))

    assert calls == ["", candidate]
    assert outcome.pdf is None
    assert outcome.attempts == 1
    assert outcome.result is not None
    assert outcome.result.status is FileStatus.WRONG_PASSWORD
    assert candidate not in repr(outcome.result)
    assert candidate not in (outcome.result.error or "")
    assert "raw provider error" not in (outcome.result.error or "")


def test_authentication_cancellation_stops_before_later_passwords(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = CancellationToken()
    later_password_attempted = False

    def fake_open(_source: Path, password: str) -> FakePdf:
        nonlocal later_password_attempted
        if password == "":
            raise pikepdf.PasswordError("authentication failed")
        if password == "first":
            token.cancel()
            raise pikepdf.PasswordError("authentication failed")
        later_password_attempted = True
        pytest.fail("A later password was attempted after cancellation")

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(
        tmp_path / "source.pdf",
        ("first", "private-later-password"),
        token,
    )

    assert outcome.result is not None
    assert outcome.result.status is FileStatus.CANCELLED
    assert outcome.attempts == 1
    assert not later_password_attempted
    assert "private-later-password" not in repr(outcome.result)


def test_cancelled_engine_does_not_authenticate_or_touch_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output = tmp_path / "output"
    output.mkdir()
    token = CancellationToken()
    token.cancel()
    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        lambda *_args, **_kwargs: pytest.fail("Authentication ran after cancellation"),
    )

    result = unlock_pdf(source, output, ("secret",), cancellation_token=token)

    assert result.status is FileStatus.CANCELLED
    assert result.attempts == 0
    assert list(output.iterdir()) == []


def test_cancellation_after_pdf_write_cleans_temporary_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"encrypted source")
    output = tmp_path / "output"
    output.mkdir()
    token = CancellationToken()
    pdf = FakePdf(is_encrypted=True)

    class CancellingPdf(FakePdf):
        def save(self, filename: BinaryIO, *, encryption: bool) -> None:
            super().save(filename, encryption=encryption)
            token.cancel()

    cancelling_pdf = CancellingPdf(is_encrypted=True)
    calls = 0

    def fake_open(_source: Path, _password: str) -> FakePdf:
        nonlocal calls
        calls += 1
        return pdf if calls == 1 else cancelling_pdf

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)
    monkeypatch.setattr(
        pdf_engine,
        "_verify_output",
        lambda *_args: pytest.fail("Verification ran after cancellation"),
    )
    monkeypatch.setattr(
        pdf_engine.output_service,
        "publish_output",
        lambda *_args: pytest.fail("Output was published after cancellation"),
    )
    cleanup = pdf_engine.output_service.cleanup_temporary_output
    cleaned: list[Path] = []

    def tracked_cleanup(path: Path) -> None:
        cleaned.append(path)
        cleanup(path)

    monkeypatch.setattr(
        pdf_engine.output_service,
        "cleanup_temporary_output",
        tracked_cleanup,
    )

    result = unlock_pdf(
        source,
        output,
        ("candidate",),
        cancellation_token=token,
    )

    assert result.status is FileStatus.CANCELLED
    assert result.attempts == 1
    assert len(cleaned) == 1
    assert not cleaned[0].path.parent.exists()
    assert list(output.iterdir()) == []


def test_non_password_candidate_error_stops_later_passwords(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        if password == "":
            raise pikepdf.PasswordError("authentication failed")
        raise pikepdf.PikepdfError("malformed PDF")

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(
        tmp_path / "source.pdf",
        ("first", "second"),
    )

    assert calls == ["", "first"]
    assert outcome.attempts == 1
    assert outcome.result is not None
    assert outcome.result.status is FileStatus.INVALID_PDF


@pytest.mark.parametrize(
    ("exception", "status"),
    [
        (OSError("private path"), FileStatus.IO_ERROR),
        (pikepdf.PikepdfError("invalid document"), FileStatus.INVALID_PDF),
        (
            pikepdf.PikepdfError("unsupported encryption algorithm"),
            FileStatus.UNSUPPORTED_ENCRYPTION,
        ),
    ],
)
def test_non_password_open_errors_are_classified_without_retries(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    exception: Exception,
    status: FileStatus,
) -> None:
    calls: list[str] = []

    def fake_open(_source: Path, password: str) -> FakePdf:
        calls.append(password)
        raise exception

    monkeypatch.setattr(pdf_engine, "_open_pdf", fake_open)

    outcome = pdf_engine._authenticate_source(
        tmp_path / "source.pdf",
        ("candidate", "second"),
    )

    assert calls == [""]
    assert outcome.pdf is None
    assert outcome.attempts == 0
    assert outcome.result is not None
    assert outcome.result.status is status


def test_unlock_pdf_saves_to_new_path_and_preserves_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"encrypted source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    pdf = FakePdf(is_encrypted=True)
    operations: list[str] = []

    def authenticated(*_args, **_kwargs) -> object:
        return pdf_engine._AuthenticationOutcome(pdf=pdf, result=None, attempts=2)

    monkeypatch.setattr(pdf_engine, "_authenticate_source", authenticated)
    monkeypatch.setattr(
        pdf_engine,
        "_verify_output",
        lambda _path, _page_count: operations.append("verified"),
    )
    publish_output = pdf_engine.output_service.publish_output

    def tracked_publish(temporary: Path, destination: Path) -> None:
        operations.append("published")
        publish_output(temporary, destination)

    monkeypatch.setattr(
        pdf_engine.output_service,
        "publish_output",
        tracked_publish,
    )

    result = unlock_pdf(source, output_directory, ("candidate",))

    destination = output_directory / source.name
    assert result.status is FileStatus.UNLOCKED
    assert result.destination == destination
    assert result.attempts == 2
    assert destination.read_bytes() == b"decrypted PDF content"
    assert source.read_bytes() == b"encrypted source"
    assert pdf.saved_encryption is False
    assert pdf.closed
    assert list(output_directory.iterdir()) == [destination]
    assert operations == ["verified", "published"]


def test_unlock_pdf_writes_to_explicit_destination_in_output_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"encrypted source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    destination = output_directory / "source (2).pdf"
    pdf = FakePdf(is_encrypted=True)
    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        lambda *_args, **_kwargs: pdf_engine._AuthenticationOutcome(
            pdf=pdf,
            result=None,
            attempts=1,
        ),
    )
    monkeypatch.setattr(
        pdf_engine,
        "_verify_output",
        lambda _path, _page_count: None,
    )

    result = unlock_pdf(
        source,
        output_directory,
        ("candidate",),
        destination=destination,
    )

    assert result.status is FileStatus.UNLOCKED
    assert result.destination == destination
    assert destination.read_bytes() == b"decrypted PDF content"
    assert source.read_bytes() == b"encrypted source"


def test_unlock_pdf_rejects_destination_outside_output_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    def authentication_must_not_run(
        _source: Path,
        _passwords: tuple[str, ...],
    ) -> object:
        pytest.fail("Authentication ran for a destination outside the output folder")

    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        authentication_must_not_run,
    )

    result = unlock_pdf(
        source,
        output_directory,
        ("candidate",),
        destination=tmp_path / "outside.pdf",
    )

    assert result.status is FileStatus.NAME_COLLISION
    assert result.destination is None


def test_existing_destination_is_reported_before_authentication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    destination = output_directory / source.name
    destination.write_bytes(b"existing")

    def authentication_must_not_run(
        _source: Path,
        _passwords: tuple[str, ...],
    ) -> object:
        pytest.fail("Authentication ran despite an existing destination")

    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        authentication_must_not_run,
    )

    result = unlock_pdf(source, output_directory, ("candidate",))

    assert result.status is FileStatus.OUTPUT_EXISTS
    assert result.destination is None
    assert destination.read_bytes() == b"existing"
    assert source.read_bytes() == b"source"


def test_missing_source_returns_safe_io_error(tmp_path: Path) -> None:
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    result = unlock_pdf(
        tmp_path / "missing.pdf",
        output_directory,
        ("candidate",),
    )

    assert result.status is FileStatus.IO_ERROR
    assert result.destination is None
    assert "missing.pdf" not in (result.error or "")
    assert list(output_directory.iterdir()) == []


def test_destination_symlink_is_rejected_by_engine(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    target = tmp_path / "target.pdf"
    target.write_bytes(b"target")
    destination = output_directory / source.name

    try:
        destination.symlink_to(target)
    except OSError as error:
        pytest.skip(f"Symlink creation is unavailable: {error}")

    result = unlock_pdf(source, output_directory, ("candidate",))

    assert result.status is FileStatus.NAME_COLLISION
    assert result.destination is None
    assert target.read_bytes() == b"target"


def test_source_destination_alias_is_rejected_before_authentication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")

    def authentication_must_not_run(
        _source: Path,
        _passwords: tuple[str, ...],
    ) -> object:
        pytest.fail("Authentication ran despite a source/destination alias")

    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        authentication_must_not_run,
    )

    result = unlock_pdf(source, tmp_path, ("candidate",))

    assert result.status is FileStatus.NAME_COLLISION
    assert source.read_bytes() == b"source"


def test_save_failure_returns_safe_io_error_and_cleans_temporary_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    pdf = FakePdf(is_encrypted=True, save_error=OSError("private output path"))
    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        lambda *_args, **_kwargs: pdf_engine._AuthenticationOutcome(
            pdf=pdf,
            result=None,
            attempts=1,
        ),
    )

    result = unlock_pdf(source, output_directory, ("candidate",))

    assert result.status is FileStatus.IO_ERROR
    assert result.destination is None
    assert "private output path" not in (result.error or "")
    assert pdf.closed
    assert list(output_directory.iterdir()) == []


def test_pikepdf_save_error_returns_io_error_and_cleans_temporary_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    pdf = FakePdf(
        is_encrypted=True,
        save_error=pikepdf.PikepdfError("private provider error"),
    )
    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        lambda *_args, **_kwargs: pdf_engine._AuthenticationOutcome(
            pdf=pdf,
            result=None,
            attempts=1,
        ),
    )

    result = unlock_pdf(source, output_directory, ("candidate",))

    assert result.status is FileStatus.IO_ERROR
    assert result.destination is None
    assert "private provider error" not in (result.error or "")
    assert pdf.closed
    assert list(output_directory.iterdir()) == []


def test_temporary_cleanup_failure_is_reported_and_leaves_no_final_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    pdf = FakePdf(is_encrypted=True, save_error=OSError("write failed"))

    def authenticated(*_args, **_kwargs) -> object:
        return pdf_engine._AuthenticationOutcome(pdf=pdf, result=None, attempts=1)

    staged = []

    def fail_cleanup(temporary) -> None:
        staged.append(temporary)
        raise PermissionError("private temporary path")

    with monkeypatch.context() as patch:
        patch.setattr(pdf_engine, "_authenticate_source", authenticated)
        patch.setattr(
            pdf_engine.output_service,
            "cleanup_temporary_output",
            fail_cleanup,
        )
        result = unlock_pdf(source, output_directory, ("candidate",))

    assert result.status is FileStatus.IO_ERROR
    assert result.error == "Unable to create the output PDF."
    assert result.warning == "Unable to remove the temporary output file."
    assert pdf.closed
    temporary_files = list(output_directory.iterdir())
    assert len(temporary_files) == 1
    assert temporary_files[0].name.startswith(".pdf-unlocker-")
    pdf_engine.output_service.cleanup_temporary_output(staged[0])


def test_verification_failure_publishes_nothing_and_hides_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    pdf = FakePdf(is_encrypted=True)
    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        lambda *_args, **_kwargs: pdf_engine._AuthenticationOutcome(
            pdf=pdf,
            result=None,
            attempts=1,
        ),
    )

    def fail_verification(_path: Path, _page_count: int) -> None:
        raise pdf_engine.OutputVerificationError("private verification details")

    monkeypatch.setattr(pdf_engine, "_verify_output", fail_verification)

    result = unlock_pdf(source, output_directory, ("candidate",))

    assert result.status is FileStatus.VERIFICATION_FAILED
    assert result.destination is None
    assert "private verification details" not in (result.error or "")
    assert pdf.closed
    assert list(output_directory.iterdir()) == []


def test_concurrent_output_creation_is_not_overwritten_or_left_partial(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    pdf = FakePdf(is_encrypted=True)
    monkeypatch.setattr(
        pdf_engine,
        "_authenticate_source",
        lambda *_args, **_kwargs: pdf_engine._AuthenticationOutcome(
            pdf=pdf,
            result=None,
            attempts=1,
        ),
    )
    monkeypatch.setattr(pdf_engine, "_verify_output", lambda _path, _pages: None)
    real_link = pdf_engine.output_service.os.link
    destination = output_directory / source.name

    def create_competing_file(
        source_path: str | os.PathLike[str],
        target_path: str | os.PathLike[str],
        *args: object,
        **kwargs: object,
    ) -> None:
        destination.write_bytes(b"concurrent output")
        real_link(source_path, target_path, *args, **kwargs)

    monkeypatch.setattr(
        pdf_engine.output_service.os,
        "link",
        create_competing_file,
    )

    result = unlock_pdf(source, output_directory, ("candidate",))

    assert result.status is FileStatus.OUTPUT_EXISTS
    assert destination.read_bytes() == b"concurrent output"
    assert source.read_bytes() == b"source"
    assert list(output_directory.iterdir()) == [destination]


def _write_pdf(
    path: Path,
    *,
    page_count: int,
    encrypted: bool = False,
) -> None:
    with pikepdf.Pdf.new() as pdf:
        for _ in range(page_count):
            pdf.add_blank_page()
        if encrypted:
            pdf.save(
                path,
                encryption=pikepdf.Encryption(
                    owner="test-owner",
                    user="test-password",
                    R=6,
                ),
            )
        else:
            pdf.save(path, encryption=False)


def test_verify_output_accepts_unencrypted_pdf_with_matching_page_count(
    tmp_path: Path,
) -> None:
    output = tmp_path / "output.pdf"
    _write_pdf(output, page_count=2)

    pdf_engine._verify_output(output, 2)


def test_verify_output_rejects_wrong_page_count(tmp_path: Path) -> None:
    output = tmp_path / "output.pdf"
    _write_pdf(output, page_count=1)

    with pytest.raises(pdf_engine.OutputVerificationError):
        pdf_engine._verify_output(output, 2)


@pytest.mark.parametrize("contents", [b"", b"not a PDF"])
def test_verify_output_rejects_empty_or_invalid_file(
    tmp_path: Path,
    contents: bytes,
) -> None:
    output = tmp_path / "output.pdf"
    output.write_bytes(contents)

    with pytest.raises(pdf_engine.OutputVerificationError):
        pdf_engine._verify_output(output, 1)


def test_verify_output_rejects_encrypted_file(tmp_path: Path) -> None:
    output = tmp_path / "encrypted.pdf"
    _write_pdf(output, page_count=1, encrypted=True)

    with pytest.raises(pdf_engine.OutputVerificationError):
        pdf_engine._verify_output(output, 1)


def test_verify_output_rejects_encrypted_file_with_empty_password(
    tmp_path: Path,
) -> None:
    output = tmp_path / "encrypted-empty-password.pdf"
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        pdf.save(
            output,
            encryption=pikepdf.Encryption(
                owner="test-owner",
                user="",
                R=6,
            ),
        )

    with pytest.raises(
        pdf_engine.OutputVerificationError,
        match="still encrypted",
    ):
        pdf_engine._verify_output(output, 1)
