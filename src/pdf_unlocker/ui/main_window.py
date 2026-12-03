"""Primary desktop window and M3 user interactions."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdf_unlocker.config.settings import SettingsStore, Theme
from pdf_unlocker.ui.file_table import FileTableWidget
from pdf_unlocker.ui.password_list import PasswordListWidget
from pdf_unlocker.ui.theme_manager import ThemeManager


class DropZone(QFrame):
    """Accept local file and folder URLs and forward them to the window."""

    paths_dropped = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        title = QLabel("Drag and drop PDF files or folders here", self)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        hint = QLabel("Folders are scanned according to the option below.", self)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)
        self.setMinimumHeight(82)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls() and any(
            url.isLocalFile() for url in event.mimeData().urls()
        ):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = [
            Path(url.toLocalFile())
            for url in event.mimeData().urls()
            if url.isLocalFile()
        ]
        if paths:
            self.paths_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class MainWindow(QMainWindow):
    """M3 desktop interface; PDF execution is connected in M4."""

    def __init__(self, settings: SettingsStore | None = None) -> None:
        super().__init__()
        self.setWindowTitle("PDF Unlocker")
        self.setMinimumSize(760, 680)
        self.resize(980, 820)

        application = QApplication.instance()
        if not isinstance(application, QApplication):
            raise RuntimeError("A QApplication must exist before creating the window.")

        self.settings = settings if settings is not None else SettingsStore()
        self.theme_manager = ThemeManager(application, self.settings)
        self.setWindowIcon(
            QIcon(
                str(
                    Path(__file__).parent.parent
                    / "resources"
                    / "icons"
                    / "pdf-unlocker.svg"
                )
            )
        )
        self._build_ui()
        self._restore_preferences()

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        header = QHBoxLayout()
        title = QLabel("PDF Unlocker", self)
        title.setObjectName("windowTitle")
        header.addWidget(title)
        header.addStretch(1)

        self.theme_combo = QComboBox(self)
        self.theme_combo.setObjectName("themeSelector")
        self.theme_combo.setAccessibleName("Application theme")
        for theme, label in (
            (Theme.SYSTEM, "System"),
            (Theme.LIGHT, "Light"),
            (Theme.DARK, "Dark"),
        ):
            self.theme_combo.addItem(label, theme.value)
        self.theme_combo.setCurrentIndex(
            self.theme_combo.findData(self.theme_manager.theme.value)
        )
        self.theme_combo.currentIndexChanged.connect(self._theme_changed)
        header.addWidget(QLabel("Theme", self))
        header.addWidget(self.theme_combo)

        self.reset_button = QPushButton("Reset Preferences", self)
        self.reset_button.clicked.connect(self._reset_preferences)
        header.addWidget(self.reset_button)
        layout.addLayout(header)

        documents = QGroupBox("Documents", self)
        documents_layout = QVBoxLayout(documents)
        self.drop_zone = DropZone(documents)
        self.drop_zone.paths_dropped.connect(self.add_paths)
        documents_layout.addWidget(self.drop_zone)

        file_controls = QHBoxLayout()
        self.add_files_button = QPushButton("Add Files", documents)
        self.add_files_button.clicked.connect(self._choose_files)
        file_controls.addWidget(self.add_files_button)

        self.add_folder_button = QPushButton("Add Folder", documents)
        self.add_folder_button.clicked.connect(self._choose_folder)
        file_controls.addWidget(self.add_folder_button)

        self.recursive_checkbox = QCheckBox("Include subdirectories", documents)
        self.recursive_checkbox.setObjectName("recursiveScan")
        self.recursive_checkbox.toggled.connect(self._recursive_changed)
        file_controls.addWidget(self.recursive_checkbox)
        file_controls.addStretch(1)

        self.remove_selected_button = QPushButton("Remove Selected", documents)
        self.remove_selected_button.clicked.connect(self._remove_selected)
        file_controls.addWidget(self.remove_selected_button)

        self.clear_files_button = QPushButton("Clear All", documents)
        self.clear_files_button.clicked.connect(self._clear_files)
        file_controls.addWidget(self.clear_files_button)
        documents_layout.addLayout(file_controls)

        self.file_table = FileTableWidget(documents)
        documents_layout.addWidget(self.file_table)
        layout.addWidget(documents, 3)

        passwords = QGroupBox("Passwords", self)
        passwords_layout = QVBoxLayout(passwords)
        self.password_list = PasswordListWidget(passwords)
        self.password_list.passwords_changed.connect(self._update_validation)
        passwords_layout.addWidget(self.password_list)
        layout.addWidget(passwords)

        output = QGroupBox("Output Directory", self)
        output_layout = QHBoxLayout(output)
        self.output_directory = QLineEdit(output)
        self.output_directory.setObjectName("outputDirectory")
        self.output_directory.setPlaceholderText("Choose an existing output folder")
        self.output_directory.textChanged.connect(self._update_validation)
        output_layout.addWidget(self.output_directory, 1)
        self.browse_output_button = QPushButton("Browse…", output)
        self.browse_output_button.clicked.connect(self._choose_output_directory)
        output_layout.addWidget(self.browse_output_button)
        layout.addWidget(output)

        footer = QHBoxLayout()
        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("validationMessage")
        self.validation_label.setWordWrap(True)
        footer.addWidget(self.validation_label, 1)
        self.unlock_button = QPushButton("Unlock PDFs", self)
        self.unlock_button.setObjectName("unlockButton")
        self.unlock_button.clicked.connect(self._show_m4_notice)
        footer.addWidget(self.unlock_button)
        layout.addLayout(footer)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setAccessibleName("Batch progress")
        self.progress_bar.setToolTip("Batch progress will be available in M4.")
        self.progress_bar.setEnabled(False)
        layout.addWidget(self.progress_bar)

        self.statusBar().showMessage("Ready")
        self._update_validation()

    def _restore_preferences(self) -> None:
        self.recursive_checkbox.setChecked(self.settings.recursive_scan())
        geometry = self.settings.window_geometry()
        if geometry is not None:
            self.restoreGeometry(geometry)

    def add_paths(self, paths: Sequence[str | Path]) -> None:
        """Add paths from dialogs or the drop zone."""
        local_paths = [Path(path) for path in paths]
        self.file_table.add_inputs(
            local_paths,
            recursive=self.recursive_checkbox.isChecked(),
        )
        self._update_validation()

    def _choose_files(self) -> None:
        filenames, _selected_filter = QFileDialog.getOpenFileNames(
            self,
            "Select PDF files",
            "",
            "PDF files (*.pdf *.PDF)",
        )
        if filenames:
            self.add_paths(filenames)

    def _choose_folder(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Select a folder")
        if directory:
            self.add_paths([directory])

    def _choose_output_directory(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select output directory",
            self.output_directory.text(),
        )
        if directory:
            self.output_directory.setText(directory)

    def _remove_selected(self) -> None:
        self.file_table.remove_selected()
        self._update_validation()

    def _clear_files(self) -> None:
        self.file_table.clear_inputs()
        self._update_validation()

    def _recursive_changed(self, recursive: bool) -> None:
        self.settings.set_recursive_scan(recursive)
        self.file_table.set_recursive(recursive)
        self._update_validation()

    def _theme_changed(self, index: int) -> None:
        theme = self.theme_combo.itemData(index)
        if isinstance(theme, str):
            self.theme_manager.set_theme(Theme(theme))

    def _reset_preferences(self) -> None:
        self.settings.reset()
        self.theme_manager.set_theme(Theme.SYSTEM)
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(Theme.SYSTEM.value))
        self.recursive_checkbox.setChecked(False)
        self.resize(980, 820)

    def _update_validation(self, *_args: object) -> None:
        if self.file_table.valid_input_count == 0:
            message = "Add at least one readable PDF file."
        elif self.password_list.count == 0:
            message = "Add at least one password entry."
        else:
            output_text = self.output_directory.text()
            try:
                output = Path(output_text).expanduser()
                output_is_writable = (
                    bool(output_text) and output.is_dir() and os.access(output, os.W_OK)
                )
            except (OSError, RuntimeError, ValueError):
                output_is_writable = False
            if not output_is_writable:
                message = "Choose an existing, writable output directory."
            else:
                message = "Ready. Batch processing will be connected in M4."
        ready = message.startswith("Ready.")
        self.validation_label.setText(message)
        self.unlock_button.setEnabled(ready)
        self.unlock_button.setToolTip(
            "PDF processing will be enabled in the next milestone."
        )

    def _show_m4_notice(self) -> None:
        QMessageBox.information(
            self,
            "Processing not available yet",
            "The M3 interface is ready. PDF processing will be connected in M4.",
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        self.settings.set_recursive_scan(self.recursive_checkbox.isChecked())
        self.settings.set_window_geometry(self.saveGeometry())
        self.password_list.clear_passwords()
        event.accept()
