"""Primary desktop window and responsive batch processing."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (
    QCloseEvent,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
)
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
from pdf_unlocker.core.cancellation import CancellationToken
from pdf_unlocker.models import BatchSummary, FileStatus, ProcessingResult
from pdf_unlocker.ui.file_table import FileTableWidget
from pdf_unlocker.ui.password_list import PasswordListWidget
from pdf_unlocker.ui.theme_manager import ThemeManager
from pdf_unlocker.ui.worker import BatchWorker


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
    """Responsive desktop interface for sequential PDF batches."""

    def __init__(self, settings: SettingsStore | None = None) -> None:
        super().__init__()
        self.setWindowTitle("PDF Unlocker")
        self.setMinimumSize(760, 680)
        self.resize(980, 820)

        application = QApplication.instance()
        if not isinstance(application, QApplication):
            raise RuntimeError("A QApplication must exist before creating the window.")

        self._thread: QThread | None = None
        self._worker: BatchWorker | None = None
        self._cancellation_token: CancellationToken | None = None
        self._batch_summary: BatchSummary | None = None
        self._batch_failed = False
        self._close_when_done = False
        self._close_decision_pending = False
        self._completion_deferred = False
        self._is_processing = False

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
        self.file_table.selection_changed.connect(self._update_validation)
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
        self.unlock_button.clicked.connect(self._start_batch)
        footer.addWidget(self.unlock_button)

        self.cancel_button = QPushButton("Cancel", self)
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_batch)
        footer.addWidget(self.cancel_button)

        self.open_output_button = QPushButton("Open Output Folder", self)
        self.open_output_button.setObjectName("openOutputButton")
        self.open_output_button.clicked.connect(self._open_output_directory)
        footer.addWidget(self.open_output_button)
        layout.addLayout(footer)

        self.progress_label = QLabel("Ready", self)
        self.progress_label.setObjectName("progressMessage")
        layout.addWidget(self.progress_label)
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setAccessibleName("Batch progress")
        self.progress_bar.setEnabled(False)
        layout.addWidget(self.progress_bar)

        self._processing_controls = [
            self.theme_combo,
            self.reset_button,
            self.drop_zone,
            self.add_files_button,
            self.add_folder_button,
            self.recursive_checkbox,
            self.remove_selected_button,
            self.clear_files_button,
            self.file_table,
            self.password_list,
            self.output_directory,
            self.browse_output_button,
            self.unlock_button,
            self.open_output_button,
        ]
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

    def _clear_files(self) -> None:
        self.file_table.clear_inputs()

    def _recursive_changed(self, recursive: bool) -> None:
        self.settings.set_recursive_scan(recursive)
        self.file_table.set_recursive(recursive)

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
        if self.file_table.is_scanning:
            message = "Scanning selected files and folders…"
        elif self.file_table.valid_input_count == 0:
            message = "Add at least one readable PDF file."
        elif self.password_list.count == 0:
            message = "Add at least one password entry."
        else:
            output = self._existing_output_directory()
            if output is None or not os.access(output, os.W_OK):
                message = "Choose an existing, writable output directory."
            else:
                message = "Ready to process."
        ready = message == "Ready to process."
        self.validation_label.setText(message)
        self.unlock_button.setEnabled(ready and not self._is_processing)
        output = self._existing_output_directory()
        self.open_output_button.setEnabled(
            output is not None and not self._is_processing
        )

    def _existing_output_directory(self) -> Path | None:
        output_text = self.output_directory.text()
        if not output_text:
            return None
        try:
            output = Path(output_text).expanduser()
            return output if output.is_dir() else None
        except (OSError, RuntimeError, ValueError):
            return None

    def _start_batch(self) -> None:
        self._update_validation()
        if self._is_processing or not self.unlock_button.isEnabled():
            return
        output = self._existing_output_directory()
        if output is None:
            self._update_validation()
            return

        self._batch_summary = None
        self._batch_failed = False
        self._close_when_done = False
        token = CancellationToken()
        thread = QThread(self)
        worker = BatchWorker(
            self.file_table.snapshot(),
            output,
            self.password_list.passwords(),
            token,
        )
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.batch_started.connect(
            self._on_batch_started,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.file_started.connect(
            self._on_file_started,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.file_completed.connect(
            self._on_file_completed,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.progress_updated.connect(
            self._on_progress_updated,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.batch_completed.connect(
            self._on_batch_completed,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.failed.connect(
            self._on_batch_failed,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(
            self._on_thread_finished,
            Qt.ConnectionType.QueuedConnection,
        )
        thread.finished.connect(thread.deleteLater)

        self._thread = thread
        self._worker = worker
        self._cancellation_token = token
        self.file_table.reset_statuses()
        self._set_processing(True)
        self.password_list.clear_passwords()
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.progress_label.setText("Preparing batch…")
        self.statusBar().showMessage("Preparing batch…")
        thread.start()

    def _set_processing(self, processing: bool) -> None:
        self._is_processing = processing
        for control in self._processing_controls:
            control.setEnabled(not processing)
        self.cancel_button.setEnabled(processing)
        self.progress_bar.setEnabled(processing)
        if not processing:
            self._update_validation()

    def _cancel_batch(self) -> None:
        token = self._cancellation_token
        if token is None or token.is_cancelled:
            return
        token.cancel()
        self.cancel_button.setEnabled(False)
        self.progress_label.setText("Cancelling after the current operation…")
        self.statusBar().showMessage("Cancellation requested")

    @Slot(int)
    def _on_batch_started(self, total: int) -> None:
        self.progress_bar.setRange(0, max(total, 1))
        self.progress_bar.setValue(0)
        self.progress_label.setText(f"Processing 0 of {total} files")
        self.statusBar().showMessage("Processing batch")

    @Slot(object)
    def _on_file_started(self, source: object) -> None:
        if isinstance(source, Path):
            self.file_table.set_status(source, FileStatus.PROCESSING)

    @Slot(object)
    def _on_file_completed(self, result: object) -> None:
        if isinstance(result, ProcessingResult):
            self.file_table.set_result(result)

    @Slot(int, int)
    def _on_progress_updated(self, completed: int, total: int) -> None:
        self.progress_bar.setRange(0, max(total, 1))
        self.progress_bar.setValue(completed)
        self.progress_label.setText(f"Processing {completed} of {total} files")
        self.statusBar().showMessage(f"Processed {completed} of {total} files")

    @Slot(object)
    def _on_batch_completed(self, summary: object) -> None:
        if isinstance(summary, BatchSummary):
            self._batch_summary = summary

    @Slot()
    def _on_batch_failed(self) -> None:
        self._batch_failed = True

    @Slot()
    def _on_thread_finished(self) -> None:
        self._worker = None
        self._thread = None
        self._cancellation_token = None
        self._set_processing(False)

        if self._batch_failed:
            self.file_table.reset_processing_statuses()
        if self._close_decision_pending:
            self._completion_deferred = True
            return
        if self._close_when_done:
            self._close_when_done = False
            self.close()
            return
        self._show_batch_result()

    def _show_batch_result(self) -> None:
        if self._batch_failed:
            self.progress_label.setText("Batch failed unexpectedly.")
            QMessageBox.critical(
                self,
                "Batch processing failed",
                "The batch could not be completed due to an internal error.",
            )
            return
        summary = self._batch_summary
        if summary is None:
            self.progress_label.setText("Batch finished without a summary.")
            QMessageBox.critical(
                self,
                "Batch processing failed",
                "The batch finished without a processing summary.",
            )
            return
        self.progress_label.setText(
            f"Completed: {summary.unlocked} unlocked, "
            f"{summary.already_unlocked} already unlocked, "
            f"{summary.failed} failed, {summary.cancelled} cancelled."
        )
        message = (
            f"Total files: {summary.total}\n"
            f"Unlocked: {summary.unlocked}\n"
            f"Already unlocked: {summary.already_unlocked}\n"
            f"Failed: {summary.failed}\n"
            f"Cancelled: {summary.cancelled}\n"
            f"Elapsed time: {summary.elapsed_seconds:.1f} seconds"
        )
        failures = [
            result
            for result in summary.results
            if result.status
            not in (
                FileStatus.UNLOCKED,
                FileStatus.ALREADY_UNLOCKED,
                FileStatus.CANCELLED,
            )
        ]
        if failures:
            message += "\n\nFailure details:\n" + "\n".join(
                f"{result.source.name}: {result.error or 'Processing failed.'}"
                for result in failures[:10]
            )
            if len(failures) > 10:
                message += (
                    f"\n{len(failures) - 10} more failures; hover over failed "
                    "status cells for their details."
                )
        warning_count = sum(result.warning is not None for result in summary.results)
        if warning_count:
            message += (
                f"\n\nTemporary-file cleanup warnings: {warning_count}. "
                "See the affected status cells for details."
            )
        QMessageBox.information(
            self,
            "Batch summary",
            message,
        )

    def _open_output_directory(self) -> None:
        output = self._existing_output_directory()
        if output is None:
            self._update_validation()
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(output))):
            QMessageBox.warning(
                self,
                "Unable to open output folder",
                "The output folder could not be opened by the operating system.",
            )

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._thread is not None:
            if self._thread.isRunning():
                self._close_decision_pending = True
                choice = QMessageBox.question(
                    self,
                    "Processing in progress",
                    "Cancel the batch and close after the current operation?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                self._close_decision_pending = False
                if choice != QMessageBox.StandardButton.Yes:
                    event.ignore()
                    if self._completion_deferred:
                        self._completion_deferred = False
                        self._show_batch_result()
                    return
                self._close_when_done = True
                token = self._cancellation_token
                if token is not None:
                    token.cancel()
                self.cancel_button.setEnabled(False)
                self.progress_label.setText("Cancelling before the application closes…")
                event.ignore()
                if self._thread is None:
                    QTimer.singleShot(0, self.close)
                return
            self._close_when_done = True
            event.ignore()
            return
        self.settings.set_recursive_scan(self.recursive_checkbox.isChecked())
        self.settings.set_window_geometry(self.saveGeometry())
        self.password_list.clear_passwords()
        event.accept()
