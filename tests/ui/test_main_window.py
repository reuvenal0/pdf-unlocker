"""Tests for M3 desktop interactions and validation."""

from pathlib import Path

from PySide6.QtCore import QMimeData, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QPalette
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit

from pdf_unlocker.config.settings import SettingsStore, Theme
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

    assert window.file_table.rowCount() == 2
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

    assert window.file_table.rowCount() == 1

    window.recursive_checkbox.setChecked(True)
    assert window.file_table.rowCount() == 2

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
    assert window.file_table.rowCount() == 1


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
