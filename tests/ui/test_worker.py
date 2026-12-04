"""Tests for responsive, cancellable batch processing in a QThread."""

import errno
import sys
import threading
from pathlib import Path

import pikepdf
import pytest
from PySide6.QtCore import QSettings, Qt, QThread, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QLineEdit, QMessageBox

from pdf_unlocker.config.settings import SettingsStore
from pdf_unlocker.core import output_service
from pdf_unlocker.core.batch_processor import CancellationToken
from pdf_unlocker.core.discovery import DiscoveryResult
from pdf_unlocker.models import BatchSummary, FileStatus, ProcessingResult
from pdf_unlocker.ui import worker as worker_module
from pdf_unlocker.ui.main_window import MainWindow


def _settings(tmp_path: Path) -> SettingsStore:
    settings = QSettings(
        str(tmp_path / "preferences.ini"),
        QSettings.Format.IniFormat,
    )
    settings.clear()
    return SettingsStore(settings)


def _ready_window(qtbot, tmp_path: Path) -> tuple[MainWindow, Path]:
    source = tmp_path / "source.pdf"
    source.write_bytes(b"%PDF-1.7\n")
    output = tmp_path / "output"
    output.mkdir()

    window = MainWindow(_settings(tmp_path))
    qtbot.addWidget(window)
    window.add_paths([source])
    qtbot.waitUntil(lambda: not window.file_table.is_scanning, timeout=3000)
    window.password_list.add_password()
    password = window.findChild(QLineEdit, "passwordInput")
    assert password is not None
    password.setText("test-password")
    window.output_directory.setText(str(output))
    return window, source


def _stall_batch(
    started: threading.Event,
    release: threading.Event,
    worker_thread_ids: list[int],
):
    def process(
        inputs: DiscoveryResult,
        _output: Path,
        _passwords: tuple[str, ...],
        *,
        cancellation_token: CancellationToken,
        batch_started_callback,
        file_started_callback,
        progress_callback,
    ) -> BatchSummary:
        worker_thread_ids.append(threading.get_ident())
        source = inputs.files[0]
        batch_started_callback(1)
        file_started_callback(source)
        started.set()
        release.wait(5)
        cancelled = cancellation_token.is_cancelled
        result = ProcessingResult(
            source=source,
            destination=None if cancelled else Path("output.pdf"),
            status=FileStatus.CANCELLED if cancelled else FileStatus.UNLOCKED,
            error="Processing was cancelled." if cancelled else None,
        )
        progress_callback(1, 1, result)
        return BatchSummary((result,), elapsed_seconds=0.1)

    return process


def test_worker_keeps_gui_responsive_and_cancels_cooperatively(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    started = threading.Event()
    release = threading.Event()
    worker_thread_ids: list[int] = []
    status_thread_ids: list[int] = []
    summaries: list[str] = []
    monkeypatch.setattr(
        worker_module,
        "process_batch",
        _stall_batch(started, release, worker_thread_ids),
    )
    monkeypatch.setattr(
        MainWindow,
        "_show_plain_summary",
        lambda _parent, _title, text: summaries.append(text),
    )
    window, _source = _ready_window(qtbot, tmp_path)
    gui_thread_id = threading.get_ident()
    original_set_result = window.file_table.set_result

    def record_result(result) -> None:
        status_thread_ids.append(threading.get_ident())
        original_set_result(result)

    monkeypatch.setattr(window.file_table, "set_result", record_result)
    original_height = window.minimumSizeHint().height()
    for _ in range(15):
        window.password_list.add_password()
    passwords = window.password_list.passwords()
    window.show()
    window.activateWindow()
    window.layout().activate()
    assert window.minimumSizeHint().height() <= original_height + 150
    assert window.validation_label.isVisible()
    assert not window.progress_label.isVisible()
    assert not window.progress_bar.isVisible()
    assert not window.cancel_button.isVisible()
    window.unlock_button.setFocus()
    assert window.focusWidget() is window.unlock_button
    qtbot.keyClick(window.unlock_button, Qt.Key.Key_Space)
    qtbot.waitUntil(started.is_set, timeout=3000)

    assert window._thread is not None
    assert window._thread.isRunning()
    assert not window.add_files_button.isEnabled()
    assert not window.password_list.isEnabled()
    assert not window.unlock_button.isEnabled()
    assert not window.open_output_button.isEnabled()
    assert window.cancel_button.isEnabled()
    assert window.cancel_button.isVisible()
    assert window.progress_label.isVisible()
    assert window.progress_bar.isVisible()
    assert not window.validation_label.isVisible()
    assert window.password_list.passwords() == passwords
    window.resize(560, 480)
    assert window.cancel_button.isVisible()
    assert window.progress_bar.isVisible()
    qtbot.waitUntil(
        lambda: (
            window.file_table.item(0, 2).data(Qt.ItemDataRole.UserRole)
            == FileStatus.PROCESSING
        ),
        timeout=1000,
    )

    timer_fired: list[bool] = []
    QTimer.singleShot(0, lambda: timer_fired.append(True))
    qtbot.waitUntil(lambda: bool(timer_fired), timeout=1000)

    token = window._cancellation_token
    assert token is not None
    window.cancel_button.setFocus()
    assert window.focusWidget() is window.cancel_button
    qtbot.keyClick(window.cancel_button, Qt.Key.Key_Space)
    assert token.is_cancelled
    assert window._thread.isRunning()
    assert "Cancelling" in window.progress_label.text()
    assert window.cancel_button.isVisible()
    assert not window.cancel_button.isEnabled()

    release.set()
    qtbot.waitUntil(lambda: window._thread is None, timeout=5000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)

    status_item = window.file_table.item(0, 2)
    assert status_item is not None
    assert status_item.data(Qt.ItemDataRole.UserRole) == FileStatus.CANCELLED
    assert window.add_files_button.isEnabled()
    assert window.password_list.isEnabled()
    assert window.password_list.passwords() == passwords
    assert window.unlock_button.isEnabled()
    assert window.open_output_button.isEnabled()
    assert not window.cancel_button.isVisible()
    assert not window.progress_bar.isVisible()
    assert window.validation_label.isVisible()
    assert "1 cancelled" in window.progress_label.text()
    assert worker_thread_ids and worker_thread_ids[0] != gui_thread_id
    assert status_thread_ids and all(
        thread_id == gui_thread_id for thread_id in status_thread_ids
    )
    assert summaries and "Cancelled: 1" in summaries[0]


@pytest.mark.parametrize("change", ["missing", "directory", "modified"])
def test_worker_reports_changed_file_on_original_row(
    qtbot, tmp_path, monkeypatch, change
) -> None:
    monkeypatch.setattr(MainWindow, "_show_plain_summary", lambda *_args: None)
    window, source = _ready_window(qtbot, tmp_path)
    if change == "modified":
        source.write_bytes(b"changed after selection")
    else:
        source.unlink()
        if change == "directory":
            source.mkdir()
            (source / "unlisted.pdf").touch()

    window.unlock_button.click()
    qtbot.waitUntil(lambda: window._batch_summary is not None, timeout=3000)
    qtbot.waitUntil(lambda: window._thread is None, timeout=3000)

    assert window._batch_summary.total == 1
    assert window._batch_summary.results[0].source == source
    assert (
        window.file_table.item(0, 2).data(Qt.ItemDataRole.UserRole)
        == FileStatus.IO_ERROR
    )
    assert "changed" in window.file_table.item(0, 2).toolTip()
    assert not list((tmp_path / "output").iterdir())


def test_real_batch_runs_in_worker_and_can_be_restarted(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    source = tmp_path / "locked.pdf"
    password_value = "synthetic-password"
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        pdf.save(
            source,
            encryption=pikepdf.Encryption(
                owner="synthetic-owner",
                user=password_value,
                R=6,
            ),
        )

    window = MainWindow(_settings(tmp_path))
    qtbot.addWidget(window)
    window.add_paths([source])
    window.password_list.add_password()
    password = window.findChild(QLineEdit, "passwordInput")
    nickname = window.findChild(QLineEdit, "passwordNickname")
    assert password is not None and nickname is not None
    password.setText(password_value)
    nickname.setText("Test document")
    output = tmp_path / "output"
    output.mkdir()
    window.output_directory.setText(str(output))
    summaries: list[str] = []
    opened_urls = []
    monkeypatch.setattr(
        MainWindow,
        "_show_plain_summary",
        lambda _parent, _title, text: summaries.append(text),
    )
    monkeypatch.setattr(
        QDesktopServices,
        "openUrl",
        lambda url: opened_urls.append(url) or True,
    )

    qtbot.waitUntil(window.unlock_button.isEnabled, timeout=3000)
    window.unlock_button.click()
    qtbot.waitUntil(lambda: window._thread is None, timeout=10000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)

    first_output = output / "locked.pdf"
    assert first_output.is_file()
    with pikepdf.Pdf.open(first_output) as unlocked:
        assert not unlocked.is_encrypted
        assert len(unlocked.pages) == 1
    status_item = window.file_table.item(0, 2)
    assert status_item is not None
    assert status_item.data(Qt.ItemDataRole.UserRole) == FileStatus.UNLOCKED
    assert window.progress_bar.value() == 1
    assert summaries and "Unlocked: 1" in summaries[0]
    assert password_value not in repr(summaries)
    assert window.password_list.passwords() == (password_value,)
    assert password.echoMode() is QLineEdit.EchoMode.Password
    assert nickname.text() == "Test document"
    assert window.unlock_button.isEnabled()

    window.unlock_button.click()
    qtbot.waitUntil(lambda: window._thread is None, timeout=10000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)
    assert (output / "locked (2).pdf").is_file()
    assert window.file_table.item(0, 3).text() == "locked (2).pdf"
    assert len(summaries) == 2

    window.password_list.clear_button.click()
    assert window.password_list.passwords() == ()
    assert not window.unlock_button.isEnabled()

    window.open_output_button.click()
    assert len(opened_urls) == 1
    assert Path(opened_urls[0].toLocalFile()) == output


def test_gui_batch_unlocks_multiple_exact_passwords(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    fixtures = (
        ("single-page.pdf", "manual-password-123", 1),
        ("whitespace.pdf", " leading and trailing ", 2),
        ("unicode-雪.pdf", "unicode-🔒-password", 3),
    )
    input_directory = tmp_path / "Input files -雪"
    input_directory.mkdir()
    sources: list[Path] = []
    for filename, password_value, page_count in fixtures:
        source = input_directory / filename
        with pikepdf.Pdf.new() as pdf:
            for _ in range(page_count):
                pdf.add_blank_page()
            pdf.save(
                source,
                encryption=pikepdf.Encryption(
                    owner="synthetic-owner",
                    user=password_value,
                    R=6,
                ),
            )
        with pikepdf.Pdf.open(source, password=password_value) as pdf:
            assert pdf.is_encrypted
            assert len(pdf.pages) == page_count
        sources.append(source)

    output = tmp_path / "Output folder - 雪"
    output.mkdir()
    window = MainWindow(_settings(tmp_path))
    qtbot.addWidget(window)
    window.add_paths(sources)
    qtbot.waitUntil(lambda: not window.file_table.is_scanning, timeout=3000)
    for _filename, password_value, _page_count in fixtures:
        window.password_list.add_password()
        fields = window.findChildren(QLineEdit, "passwordInput")
        fields[-1].setText(password_value)
    window.output_directory.setText(str(output))
    summary_messages: list[str] = []
    monkeypatch.setattr(
        MainWindow,
        "_show_plain_summary",
        lambda _parent, _title, text: summary_messages.append(text),
    )

    window.unlock_button.click()
    qtbot.waitUntil(lambda: window._thread is None, timeout=10000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)

    assert summary_messages and "Unlocked: 3" in summary_messages[0]
    for source, (_filename, _password_value, page_count) in zip(
        sources,
        fixtures,
        strict=True,
    ):
        output_pdf = output / source.name
        with pikepdf.Pdf.open(output_pdf) as pdf:
            assert not pdf.is_encrypted
            assert len(pdf.pages) == page_count
        matching_row = next(
            row
            for row in range(window.file_table.rowCount())
            if window.file_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            == str(source)
        )
        status_item = window.file_table.item(matching_row, 2)
        assert status_item is not None
        assert status_item.data(Qt.ItemDataRole.UserRole) == FileStatus.UNLOCKED


@pytest.mark.parametrize("operation", ["create_temporary_output", "publish_output"])
def test_output_permission_denial_explains_how_to_retry(
    qtbot, tmp_path: Path, monkeypatch, operation: str
) -> None:
    source = tmp_path / "locked.pdf"
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        pdf.save(
            source,
            encryption=pikepdf.Encryption(owner="owner", user="example", R=6),
        )
    original = source.read_bytes()
    output = tmp_path / "output"
    output.mkdir()
    window = MainWindow(_settings(tmp_path))
    qtbot.addWidget(window)
    window.add_paths([source])
    window.password_list.add_password()
    password = window.findChild(QLineEdit, "passwordInput")
    assert password is not None
    password.setText("example")
    window.output_directory.setText(str(output))

    def denied(*_args: Path) -> None:
        raise PermissionError(errno.EACCES, "private output failure", str(output))

    monkeypatch.setattr(output_service, operation, denied)
    summaries: list[str] = []
    monkeypatch.setattr(
        MainWindow,
        "_show_plain_summary",
        lambda _parent, _title, text: summaries.append(text),
    )

    qtbot.waitUntil(window.unlock_button.isEnabled, timeout=3000)
    window.unlock_button.click()
    qtbot.waitUntil(lambda: bool(summaries), timeout=5000)
    info = window.file_table.item(0, 2)
    assert info is not None
    assert info.data(Qt.ItemDataRole.UserRole) == FileStatus.IO_ERROR
    for message in (info.toolTip(), summaries[0]):
        assert "Access to the output folder was denied." in message
        assert "Choose another writable output folder." in message
        assert ("Controlled folder access" in message) == (sys.platform == "win32")
        assert str(output) not in message
        assert "private output failure" not in message
    assert list(output.iterdir()) == []
    assert source.read_bytes() == original


def test_batch_summary_shows_sanitized_per_file_failure_reasons(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    wrong_password = "synthetic-private-wrong-candidate"
    encrypted_source = tmp_path / "wrong-password.pdf"
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        pdf.save(
            encrypted_source,
            encryption=pikepdf.Encryption(
                owner="synthetic-owner",
                user="actual-test-password",
                R=6,
            ),
        )
    invalid_source = tmp_path / "corrupt.pdf"
    invalid_source.write_bytes(b"%PDF-1.7\nnot a valid PDF")
    output = tmp_path / "output"
    output.mkdir()

    window = MainWindow(_settings(tmp_path))
    qtbot.addWidget(window)
    window.add_paths([encrypted_source, invalid_source])
    qtbot.waitUntil(lambda: not window.file_table.is_scanning, timeout=3000)
    window.password_list.add_password()
    password = window.findChild(QLineEdit, "passwordInput")
    assert password is not None
    password.setText(wrong_password)
    window.output_directory.setText(str(output))
    summary_messages: list[str] = []
    monkeypatch.setattr(
        MainWindow,
        "_show_plain_summary",
        lambda _parent, _title, text: summary_messages.append(text),
    )

    window.unlock_button.click()
    qtbot.waitUntil(lambda: window._thread is None, timeout=10000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)

    assert summary_messages
    message = summary_messages[0]
    assert "wrong-password.pdf" in message
    assert "None of the supplied passwords were accepted." in message
    assert "corrupt.pdf" in message
    assert "The PDF is invalid or could not be parsed." in message
    assert wrong_password not in message


def test_close_during_processing_waits_for_cancellation(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    started = threading.Event()
    release = threading.Event()
    worker_thread_ids: list[int] = []
    monkeypatch.setattr(
        worker_module,
        "process_batch",
        _stall_batch(started, release, worker_thread_ids),
    )
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Yes,
    )
    window, _source = _ready_window(qtbot, tmp_path)
    window.show()
    window.unlock_button.click()
    qtbot.waitUntil(started.is_set, timeout=3000)

    token = window._cancellation_token
    assert token is not None
    assert not window.close()
    assert window.isVisible()
    assert token.is_cancelled
    assert window._thread is not None and window._thread.isRunning()

    release.set()
    qtbot.waitUntil(lambda: window._thread is None, timeout=5000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)

    assert not window.isVisible()
    assert window.password_list.passwords() == ()


def test_worker_failure_is_sanitized_and_restores_processing_state(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    failure_messages: list[str] = []

    def fail_with_secret(*_args, **_kwargs):
        raise RuntimeError("private-password-in-exception")

    monkeypatch.setattr(worker_module, "process_batch", fail_with_secret)
    monkeypatch.setattr(
        QMessageBox,
        "critical",
        lambda _parent, _title, text: failure_messages.append(text),
    )
    window, _source = _ready_window(qtbot, tmp_path)
    window.unlock_button.click()
    qtbot.waitUntil(lambda: window._thread is None, timeout=5000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)

    assert window.add_files_button.isEnabled()
    assert window.password_list.passwords() == ("test-password",)
    assert failure_messages
    assert "private-password-in-exception" not in repr(failure_messages)
    status_item = window.file_table.item(0, 2)
    assert status_item is not None
    assert status_item.data(Qt.ItemDataRole.UserRole) == FileStatus.PENDING


def test_close_confirmation_handles_batch_finishing_while_prompt_is_open(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    started = threading.Event()
    release = threading.Event()
    worker_thread_ids: list[int] = []
    summary_messages: list[str] = []
    monkeypatch.setattr(
        worker_module,
        "process_batch",
        _stall_batch(started, release, worker_thread_ids),
    )
    window, _source = _ready_window(qtbot, tmp_path)
    window.show()

    def finish_during_confirmation(*_args, **_kwargs):
        release.set()
        qtbot.waitUntil(lambda: window._thread is None, timeout=3000)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", finish_during_confirmation)
    monkeypatch.setattr(
        MainWindow,
        "_show_plain_summary",
        lambda _parent, _title, text: summary_messages.append(text),
    )
    window.unlock_button.click()
    qtbot.waitUntil(started.is_set, timeout=3000)

    assert not window.close()
    qtbot.waitUntil(lambda: not window.isVisible(), timeout=1000)
    qtbot.waitUntil(lambda: not window.findChildren(QThread), timeout=5000)
    assert summary_messages == []


def test_batch_summary_displays_filenames_as_plain_text(qtbot, tmp_path, monkeypatch):
    window, _source = _ready_window(qtbot, tmp_path)
    summaries = []

    def capture(dialog):
        summaries.append(
            (dialog.textFormat(), dialog.textInteractionFlags(), dialog.text())
        )
        return 0

    monkeypatch.setattr(QMessageBox, "exec", capture)
    filename = "<b>synthetic</b>.pdf"
    window._show_plain_summary("Batch summary", filename)
    assert summaries == [
        (
            Qt.TextFormat.PlainText,
            Qt.TextInteractionFlag.TextSelectableByMouse,
            filename,
        )
    ]
