"""Tests for M3 desktop interactions and validation."""

import threading
from pathlib import Path

from PySide6.QtCore import QMimeData, QPoint, QPointF, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QPalette
from PySide6.QtWidgets import QApplication, QLineEdit, QScrollArea

from pdf_unlocker.config.settings import SettingsStore, Theme
from pdf_unlocker.models import FileStatus, ProcessingResult
from pdf_unlocker.ui import file_table
from pdf_unlocker.ui.main_window import MainWindow
from pdf_unlocker.ui.path_dialog import PathDialog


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
        "pdf_unlocker.ui.main_window.choose_paths",
        lambda *_args, **_kwargs: [first],
    )
    window.add_files_button.click()
    monkeypatch.setattr(
        "pdf_unlocker.ui.main_window.choose_paths",
        lambda *_args, **_kwargs: [folder],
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
        "pdf_unlocker.ui.main_window.choose_paths",
        lambda *_args, **_kwargs: [output],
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
    nickname = window.findChild(QLineEdit, "passwordNickname")
    assert password is not None and nickname is not None
    password.setText("not-persisted")
    nickname.setText("session-label")
    assert not window.unlock_button.isEnabled()
    window.output_directory.setText(str(output))

    assert window.unlock_button.isEnabled()
    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.DARK))
    assert store.theme() is Theme.DARK
    assert qapp.palette().color(QPalette.ColorRole.Window).name() == "#111321"

    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.LIGHT))
    assert qapp.palette().color(QPalette.ColorRole.Window).name() == "#f4f5fa"
    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.SYSTEM))
    assert store.theme() is Theme.SYSTEM
    assert not window.windowIcon().isNull()

    window.close()

    assert window.password_list.passwords() == ()
    assert nickname.text() == ""
    assert set(settings.allKeys()) == {
        "preferences/recursive",
        "preferences/theme",
        "window/geometry",
    }
    settings.sync()
    saved_settings = Path(settings.fileName()).read_text(encoding="utf-8")
    assert "not-persisted" not in saved_settings
    assert "session-label" not in saved_settings


def test_system_theme_updates_when_platform_appearance_changes(
    qtbot, qapp: QApplication, tmp_path: Path, monkeypatch
) -> None:
    store, _settings_file = _settings(tmp_path)
    hints = qapp.styleHints()
    scheme = Qt.ColorScheme.Unknown
    monkeypatch.setattr(hints, "colorScheme", lambda: scheme)
    window = MainWindow(store)
    qtbot.addWidget(window)

    assert qapp.palette().window().color().name() == "#f4f5fa"

    scheme = Qt.ColorScheme.Dark
    hints.colorSchemeChanged.emit(scheme)
    assert qapp.palette().window().color().name() == "#111321"
    assert store.theme() is Theme.SYSTEM
    assert window.theme_combo.currentData() == Theme.SYSTEM

    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.DARK))
    scheme = Qt.ColorScheme.Light
    hints.colorSchemeChanged.emit(scheme)
    assert qapp.palette().window().color().name() == "#111321"

    window.theme_combo.setCurrentIndex(window.theme_combo.findData(Theme.SYSTEM))
    assert qapp.palette().window().color().name() == "#f4f5fa"


def test_workspace_reflows_with_the_same_batch_controls(qtbot, tmp_path: Path) -> None:
    source = tmp_path / "queued.pdf"
    source.touch()
    store, _settings_file = _settings(tmp_path)
    window = MainWindow(store)
    qtbot.addWidget(window)
    window.show()
    workspace = window.findChild(QScrollArea, "workspace")
    assert workspace is not None
    documents = window.drop_zone.parentWidget()
    passwords = window.password_list.parentWidget()
    footer = window.unlock_button.parentWidget()
    assert documents is not None and passwords is not None and footer is not None

    def side_by_side() -> bool:
        return (
            passwords.mapTo(window, QPoint()).x()
            > documents.mapTo(window, QPoint()).x()
        )

    qtbot.waitUntil(side_by_side)
    assert window.size().toTuple() == (1120, 720)
    assert not window.file_table.isVisible()
    empty_drop_height = window.drop_zone.height()

    window.add_paths([source])
    window.password_list.add_password()
    editor = window.findChild(QLineEdit, "passwordInput")
    assert editor is not None
    editor.setText("  sample passphrase  ")
    window.output_directory.setText(str(tmp_path))
    qtbot.waitUntil(window.unlock_button.isEnabled)
    qtbot.waitUntil(lambda: window.drop_zone.height() < empty_drop_height)
    assert window.file_table.isVisible()

    window.resize(999, 720)
    qtbot.waitUntil(lambda: not side_by_side())
    window.resize(560, 480)
    qtbot.waitUntil(lambda: workspace.verticalScrollBar().maximum() > 0)
    assert passwords.mapTo(window, QPoint()).y() > documents.mapTo(window, QPoint()).y()
    assert window.rect().contains(footer.geometry().bottomRight())
    assert window.unlock_button.isVisible()
    assert window.file_table.input_paths == (source,)
    assert editor.text() == "  sample passphrase  "
    assert editor.echoMode() is QLineEdit.EchoMode.Password
    assert window.output_directory.text() == str(tmp_path)
    assert window.unlock_button.isEnabled()

    window.activateWindow()
    add_password = window.password_list.add_button
    clear_passwords = window.password_list.clear_button
    add_password.setFocus()
    qtbot.waitUntil(add_password.hasFocus)
    qtbot.keyClick(add_password, Qt.Key.Key_Tab)
    assert window.focusWidget() is clear_passwords
    qtbot.keyClick(clear_passwords, Qt.Key.Key_Tab)
    assert window.focusWidget() is editor
    qtbot.keyClick(editor, Qt.Key.Key_Tab)
    assert window.focusWidget().accessibleName() == "Nickname for password 1 (optional)"
    qtbot.keyClick(window.focusWidget(), Qt.Key.Key_Tab)
    assert window.focusWidget().accessibleName() == "Show password 1"
    qtbot.keyClick(window.focusWidget(), Qt.Key.Key_Tab)
    assert window.focusWidget().accessibleName() == "Remove password 1"
    qtbot.keyClick(window.focusWidget(), Qt.Key.Key_Tab)
    assert window.focusWidget() is window.output_directory

    window.resize(1000, 720)
    qtbot.waitUntil(side_by_side)
    assert window.findChild(QLineEdit, "passwordInput") is editor
    assert window.unlock_button.isEnabled()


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


def test_rescan_retires_only_results_for_changed_files(qtbot, tmp_path) -> None:
    changed = tmp_path / "changed.pdf"
    stable = tmp_path / "stable.pdf"
    for path in (changed, stable):
        path.touch()
    table = file_table.FileTableWidget()
    qtbot.addWidget(table)
    table.add_inputs([changed, stable], recursive=False)
    qtbot.waitUntil(lambda: not table.is_scanning)
    for path in (changed, stable):
        table.set_result(ProcessingResult(path, path, FileStatus.UNLOCKED))
    changed.write_bytes(b"updated source")
    table.set_recursive(True)
    qtbot.waitUntil(lambda: not table.is_scanning)
    assert table.item(0, 2).text() == "Pending"
    assert table.item(0, 3).text() == ""
    assert table.item(1, 2).text() == "Unlocked"


def test_path_dialog_does_not_persist_qt_directory_history(qtbot, tmp_path):
    from PySide6.QtWidgets import QWidget

    settings = QSettings(QSettings.Scope.UserScope, "QtProject")
    settings.beginGroup("FileDialog")
    history = {key: settings.value(key) for key in settings.allKeys()}
    parent = QWidget()
    qtbot.addWidget(parent)
    dialog = PathDialog(parent, "Choose folder", directory=True, initial=str(tmp_path))
    qtbot.addWidget(dialog)
    child = tmp_path / "private"
    child.mkdir()
    dialog._location.setText(str(child))
    dialog._enter_location()
    dialog.accept()
    assert [Path(path) for path in dialog.paths] == [child]
    settings.sync()
    assert {key: settings.value(key) for key in settings.allKeys()} == history
