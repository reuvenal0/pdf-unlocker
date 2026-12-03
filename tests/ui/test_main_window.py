"""Tests for M3 desktop interactions and validation."""

import threading
from pathlib import Path

from PySide6.QtCore import QMimeData, QPointF, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QPalette
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit

from pdf_unlocker.config.settings import SettingsStore, Theme
from pdf_unlocker.ui import file_table
from pdf_unlocker.ui.main_window import MainWindow


def _settings(tmp_path: Path) -> tuple[SettingsStore, QSettings]:
    settings = QSettings(
        str(tmp_path / "preferences.ini"),
        QSettings.Format.IniFormat,
    )
    settings.clear()
    return SettingsStore(settings), settings


def test_file_and_folder_dialogs_add_inputs(qtbot, tmp_path: Path, monkeypatch) -> None:
    first = tmp_path / "first.pdf"
    first.write_bytes(b"%PDF-1.7\n")
    folder = tmp_path / "folder"
    folder.mkdir()
    second = folder / "second.pdf"
    second.write_bytes(b"%PDF-1.7\n")
    store, _settings_file = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *_args, **_kwargs: ([str(first)], "PDF files"),
    )
    window.add_files_button.click()
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *_args, **_kwargs: str(folder),
    )
    window.add_folder_button.click()

    qtbot.waitUntil(lambda: window.file_table.rowCount() == 2, timeout=3000)
    assert window.file_table.valid_input_count == 2


def test_output_directory_dialog_sets_selection(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    output = tmp_path / "output"
    output.mkdir()
    store, _settings_file = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *_args, **_kwargs: str(output),
    )

    window.browse_output_button.click()

    assert window.output_directory.text() == str(output)


def test_recursive_scan_and_remove_selected(qtbot, tmp_path: Path) -> None:
    folder = tmp_path / "inputs"
    nested = folder / "nested"
    nested.mkdir(parents=True)
    (folder / "top.pdf").write_bytes(b"%PDF-1.7\n")
    (nested / "deep.pdf").write_bytes(b"%PDF-1.7\n")
    store, _settings_file = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)
    window.add_paths([folder])

    qtbot.waitUntil(lambda: window.file_table.rowCount() == 1, timeout=3000)

    window.recursive_checkbox.setChecked(True)
    qtbot.waitUntil(lambda: window.file_table.rowCount() == 2, timeout=3000)

    removed_path = Path(window.file_table.item(0, 0).data(Qt.ItemDataRole.UserRole))
    window.file_table.selectRow(0)
    window.remove_selected_button.click()
    assert window.file_table.rowCount() == 1
    assert removed_path not in window.file_table.input_paths


def test_drop_zone_accepts_local_files(qtbot, tmp_path: Path) -> None:
    pdf = tmp_path / "dropped.pdf"
    pdf.write_bytes(b"%PDF-1.7\n")
    store, _settings_file = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)

    mime_data = QMimeData()
    mime_data.setUrls([QUrl.fromLocalFile(str(pdf))])
    drag_event = QDragEnterEvent(
        QPointF(2, 2),
        Qt.DropAction.CopyAction,
        mime_data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(window.drop_zone, drag_event)
    assert drag_event.isAccepted()

    drop_event = QDropEvent(
        QPointF(2, 2),
        Qt.DropAction.CopyAction,
        mime_data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(window.drop_zone, drop_event)

    assert drop_event.isAccepted()
    qtbot.waitUntil(lambda: window.file_table.rowCount() == 1, timeout=3000)


def test_validation_password_session_and_theme_settings(
    qtbot, qapp: QApplication, tmp_path: Path
) -> None:
    output = tmp_path / "output"
    output.mkdir()
    source = tmp_path / "locked.pdf"
    source.write_bytes(b"%PDF-1.7\n")
    store, settings = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)
    window.add_paths([source])
    qtbot.waitUntil(lambda: not window.file_table.is_scanning, timeout=3000)

    assert not window.unlock_button.isEnabled()
    window.password_list.add_password()
    password = window.findChild(QLineEdit, "passwordInput")
    assert password is not None
    password.setText("not-persisted")
    assert not window.unlock_button.isEnabled()
    window.output_directory.setText(str(output))

    assert window.unlock_button.isEnabled()
    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.DARK))
    assert store.theme() is Theme.DARK
    assert qapp.palette().color(QPalette.ColorRole.Window).name() == "#20262d"

    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.LIGHT))
    assert qapp.palette().color(QPalette.ColorRole.Window).name() == "#f5f7fa"
    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.SYSTEM))
    assert store.theme() is Theme.SYSTEM
    assert not window.windowIcon().isNull()

    window.close()

    assert window.password_list.passwords() == ()
    assert set(settings.allKeys()) == {
        "preferences/recursive",
        "preferences/theme",
        "window/geometry",
    }
    settings.sync()
    assert "not-persisted" not in Path(settings.fileName()).read_text(encoding="utf-8")


def test_slow_discovery_keeps_gui_responsive_and_discards_stale_rows(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    first = tmp_path / "first.pdf"
    first.touch()
    second = tmp_path / "second.pdf"
    second.touch()
    started = threading.Event()
    release = threading.Event()
    discover = file_table.discover_pdfs

    def slow_discovery(inputs, *, recursive):
        if inputs == (first,):
            started.set()
            release.wait(5)
        return discover(inputs, recursive=recursive)

    monkeypatch.setattr(file_table, "discover_pdfs", slow_discovery)
    store, _settings_file = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)
    window.add_paths([first])
    try:
        qtbot.waitUntil(started.is_set, timeout=3000)
        timer = threading.Event()
        QTimer.singleShot(0, timer.set)
        qtbot.waitUntil(timer.is_set, timeout=1000)
        window.clear_files_button.click()
        window.add_paths([second])
        assert window.file_table.rowCount() == 0
        assert not window.unlock_button.isEnabled()
    finally:
        release.set()
    qtbot.waitUntil(lambda: not window.file_table.is_scanning, timeout=3000)
    assert window.file_table.input_paths == (second,)


def test_remove_last_row_updates_validation_without_discovery(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    source = tmp_path / "source.pdf"
    source.touch()
    store, _settings_file = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)
    window.add_paths([source])
    window.password_list.add_password()
    window.output_directory.setText(str(tmp_path))
    qtbot.waitUntil(window.unlock_button.isEnabled, timeout=3000)
    scan_requests = []
    monkeypatch.setattr(
        window.file_table, "_request_scan", lambda: scan_requests.append(True)
    )

    window.file_table.cellWidget(0, 4).click()
    window._start_batch()

    assert not scan_requests
    assert window.file_table.rowCount() == 0
    assert not window.unlock_button.isEnabled()
    assert window._thread is None
    assert window.password_list.count == 1
