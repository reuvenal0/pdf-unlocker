"""Primary desktop window and responsive batch processing."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QLine, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (
    QCloseEvent,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QIcon,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QStyleOptionComboBox,
    QVBoxLayout,
    QWidget,
)

from pdf_unlocker.config.settings import SettingsStore, Theme
from pdf_unlocker.core.cancellation import CancellationToken
from pdf_unlocker.core.local_paths import is_supported_local_path
from pdf_unlocker.models import BatchSummary, FileStatus, ProcessingResult
from pdf_unlocker.ui.file_table import FileTableWidget
from pdf_unlocker.ui.password_list import PasswordListWidget
from pdf_unlocker.ui.path_dialog import choose_paths
from pdf_unlocker.ui.theme_manager import ThemeManager
from pdf_unlocker.ui.worker import BatchWorker

_DEFAULT_SIZE = (1120, 720)
_WORKSPACE_BREAKPOINT = 960


class _UploadIcon(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(44, 44)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.palette().color(QPalette.ColorRole.AlternateBase))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 11, 11)
        color = self.palette().color(QPalette.ColorRole.Link)
        pen = QPen(color)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLines(
            [
                QLine(22, 13, 22, 26),
                QLine(16, 19, 22, 13),
                QLine(22, 13, 28, 19),
                QLine(13, 26, 13, 31),
                QLine(13, 31, 31, 31),
                QLine(31, 31, 31, 26),
            ]
        )


class DropZone(QFrame):
    """Accept local file and folder URLs and forward them to the window."""

    paths_dropped = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setProperty("dragActive", False)
        self._layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, self)
        self._layout.setContentsMargins(12, 12, 12, 12)
        self._layout.setSpacing(12)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon = _UploadIcon(self)
        self._layout.addWidget(self._icon, alignment=Qt.AlignmentFlag.AlignCenter)

        self._title = QLabel("Drop PDFs or folders here", self)
        self._title.setObjectName("dropTitle")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setWordWrap(True)
        self._layout.addWidget(self._title)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.add_files_button = QPushButton("Add Files", self)
        actions.addWidget(self.add_files_button)
        self.add_folder_button = QPushButton("Add Folder", self)
        actions.addWidget(self.add_folder_button)
        self._layout.addLayout(actions)
        self.set_compact(False)

    def set_compact(self, compact: bool) -> None:
        self._layout.setDirection(
            QBoxLayout.Direction.LeftToRight
            if compact
            else QBoxLayout.Direction.TopToBottom
        )
        self._layout.setAlignment(
            Qt.AlignmentFlag(0) if compact else Qt.AlignmentFlag.AlignCenter
        )
        self._layout.setStretch(1, int(compact))
        self._title.setText(
            "Drop PDFs or folders" if compact else "Drop PDFs or folders here"
        )
        self._title.setAlignment(
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
            if compact
            else Qt.AlignmentFlag.AlignCenter
        )
        self.setMinimumHeight(76 if compact else 218)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed if compact else QSizePolicy.Policy.Expanding,
        )

    def _set_drag_active(self, active: bool) -> None:
        self.setProperty("dragActive", active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls() and any(
            url.isLocalFile() and is_supported_local_path(url.toLocalFile())
            for url in event.mimeData().urls()
        ):
            self._set_drag_active(True)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag_active(False)
        paths = [
            Path(url.toLocalFile())
            for url in event.mimeData().urls()
            if url.isLocalFile() and is_supported_local_path(url.toLocalFile())
        ]
        if paths:
            self.paths_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class _Workspace(QScrollArea):
    """Reflow the same two panels inside a vertically scrollable viewport."""

    def __init__(self, documents: QWidget, options: QWidget, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("workspace")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        contents = QWidget()
        contents.setObjectName("workspaceContents")
        self._panels = QBoxLayout(QBoxLayout.Direction.TopToBottom, contents)
        self._panels.setContentsMargins(0, 0, 0, 0)
        self._panels.setSpacing(16)
        self._panels.addWidget(documents, 2)
        self._panels.addWidget(options)
        self.setWidget(contents)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # Measure before any scroll bar so crossing the breakpoint is stable.
        wide = self.maximumViewportSize().width() >= _WORKSPACE_BREAKPOINT
        self._panels.setDirection(
            QBoxLayout.Direction.LeftToRight
            if wide
            else QBoxLayout.Direction.TopToBottom
        )
        self._panels.setStretch(1, int(wide))


class _ThemeSelector(QComboBox):
    """Draw a chevron that stays visible in either palette."""

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        center = (
            self.style()
            .subControlRect(
                QStyle.ComplexControl.CC_ComboBox,
                option,
                QStyle.SubControl.SC_ComboBoxArrow,
                self,
            )
            .center()
        )
        x, y = center.x(), center.y()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self.palette().color(QPalette.ColorRole.ButtonText))
        pen.setWidthF(1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLines(
            [QLine(x - 4, y - 2, x, y + 2), QLine(x, y + 2, x + 4, y - 2)]
        )


class MainWindow(QMainWindow):
    """Responsive desktop interface for sequential PDF batches."""

    def __init__(self, settings: SettingsStore | None = None) -> None:
        super().__init__()
        self.setWindowTitle("PDF Unlocker")
        self.setMinimumSize(560, 480)
        self.resize(*_DEFAULT_SIZE)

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
        central.setObjectName("appCanvas")
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(16)
        layout.addWidget(self._build_header(central))

        documents = self._build_documents(central)
        options = QWidget(central)
        options_layout = QVBoxLayout(options)
        options_layout.setContentsMargins(0, 0, 0, 0)
        options_layout.setSpacing(16)
        options_layout.addWidget(self._build_passwords(options))
        options_layout.addWidget(self._build_output(options))
        options_layout.addStretch(1)
        self._workspace = _Workspace(documents, options, central)
        layout.addWidget(self._workspace, 1)
        layout.addWidget(self._build_footer(central))

        self._processing_controls = [
            self.theme_combo,
            self.reset_button,
            self.drop_zone,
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
        self._update_queue()

    def _build_header(self, parent: QWidget) -> QWidget:
        header = QWidget(parent)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 2, 0, 4)
        layout.setSpacing(10)

        icon = QLabel(header)
        icon.setPixmap(self.windowIcon().pixmap(32, 32))
        layout.addWidget(icon)
        title = QLabel("PDF Unlocker", header)
        title.setObjectName("windowTitle")
        layout.addWidget(title)
        layout.addStretch()

        self.theme_combo = _ThemeSelector(header)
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
        theme_label = QLabel("Theme", header)
        theme_label.setObjectName("secondaryText")
        theme_label.setBuddy(self.theme_combo)
        layout.addWidget(theme_label)
        layout.addWidget(self.theme_combo)

        self.reset_button = QPushButton("Reset Preferences", header)
        self.reset_button.setProperty("quiet", True)
        self.reset_button.clicked.connect(self._reset_preferences)
        layout.addWidget(self.reset_button)
        return header

    @staticmethod
    def _panel(title: str, parent: QWidget) -> tuple[QFrame, QVBoxLayout]:
        panel = QFrame(parent)
        panel.setProperty("panel", True)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        heading = QLabel(title, panel)
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        return panel, layout

    def _build_documents(self, parent: QWidget) -> QWidget:
        documents = QFrame(parent)
        documents.setProperty("panel", True)
        layout = QVBoxLayout(documents)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)

        heading = QHBoxLayout()
        title = QLabel("Documents", documents)
        title.setObjectName("sectionTitle")
        heading.addWidget(title)
        heading.addStretch()
        self._document_count = QLabel(documents)
        self._document_count.setObjectName("queueCount")
        heading.addWidget(self._document_count)
        layout.addLayout(heading)

        self.drop_zone = DropZone(documents)
        self.drop_zone.paths_dropped.connect(self.add_paths)
        self.add_files_button = self.drop_zone.add_files_button
        self.add_files_button.clicked.connect(self._choose_files)
        self.add_folder_button = self.drop_zone.add_folder_button
        self.add_folder_button.clicked.connect(self._choose_folder)
        layout.addWidget(self.drop_zone)

        self.file_table = FileTableWidget(documents)
        self.file_table.selection_changed.connect(self._update_queue)
        self.file_table.itemSelectionChanged.connect(self._update_queue_controls)
        layout.addWidget(self.file_table, 1)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.recursive_checkbox = QCheckBox("Include subdirectories", documents)
        self.recursive_checkbox.setObjectName("recursiveScan")
        self.recursive_checkbox.toggled.connect(self._recursive_changed)
        controls.addWidget(self.recursive_checkbox)
        controls.addStretch()

        self.remove_selected_button = QPushButton("Remove Selected", documents)
        self.remove_selected_button.setProperty("quiet", True)
        self.remove_selected_button.clicked.connect(self._remove_selected)
        controls.addWidget(self.remove_selected_button)

        self.clear_files_button = QPushButton("Clear All", documents)
        self.clear_files_button.setProperty("quiet", True)
        self.clear_files_button.clicked.connect(self._clear_files)
        controls.addWidget(self.clear_files_button)
        layout.addLayout(controls)
        return documents

    def _build_passwords(self, parent: QWidget) -> QWidget:
        panel, layout = self._panel("Passwords", parent)
        self.password_list = PasswordListWidget(panel)
        self.password_list.passwords_changed.connect(self._update_validation)
        layout.addWidget(self.password_list)
        return panel

    def _build_output(self, parent: QWidget) -> QWidget:
        panel, layout = self._panel("Output Folder", parent)
        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.output_directory = QLineEdit(panel)
        self.output_directory.setObjectName("outputDirectory")
        self.output_directory.setAccessibleName("Output folder")
        self.output_directory.setPlaceholderText("Choose a folder")
        self.output_directory.textChanged.connect(self._update_validation)
        controls.addWidget(self.output_directory, 1)
        self.browse_output_button = QPushButton("Browse…", panel)
        self.browse_output_button.clicked.connect(self._choose_output_directory)
        controls.addWidget(self.browse_output_button)
        layout.addLayout(controls)
        return panel

    def _build_footer(self, parent: QWidget) -> QWidget:
        footer = QFrame(parent)
        footer.setObjectName("actionFooter")
        layout = QVBoxLayout(footer)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        layout.addLayout(row)

        messages = QVBoxLayout()
        messages.setSpacing(3)
        self.progress_label = QLabel(footer)
        self.progress_label.setObjectName("progressMessage")
        self.progress_label.setWordWrap(True)
        self.progress_label.hide()
        messages.addWidget(self.progress_label)
        self.validation_label = QLabel(footer)
        self.validation_label.setObjectName("validationMessage")
        self.validation_label.setWordWrap(True)
        messages.addWidget(self.validation_label)
        row.addLayout(messages, 1)

        self.open_output_button = QPushButton("Open Output Folder", footer)
        self.open_output_button.setObjectName("openOutputButton")
        self.open_output_button.clicked.connect(self._open_output_directory)
        row.addWidget(self.open_output_button)

        self.cancel_button = QPushButton("Cancel", footer)
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.setEnabled(False)
        self.cancel_button.hide()
        self.cancel_button.clicked.connect(self._cancel_batch)
        row.addWidget(self.cancel_button)

        self.unlock_button = QPushButton("Unlock PDFs", footer)
        self.unlock_button.setObjectName("unlockButton")
        self.unlock_button.clicked.connect(self._start_batch)
        row.addWidget(self.unlock_button)

        self.progress_bar = QProgressBar(footer)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setAccessibleName("Batch progress")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar)
        return footer

    def _update_queue(self) -> None:
        count = self.file_table.rowCount()
        self._document_count.setText(f"{count} {'item' if count == 1 else 'items'}")
        self.drop_zone.set_compact(count > 0)
        self.file_table.setVisible(count > 0)
        self._update_queue_controls()
        self._update_validation()

    def _update_queue_controls(self) -> None:
        self.remove_selected_button.setEnabled(
            not self._is_processing and self.file_table.selectionModel().hasSelection()
        )
        self.clear_files_button.setEnabled(
            not self._is_processing and self.file_table.has_inputs
        )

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
        filenames = choose_paths(self, "Select PDF files")
        if filenames:
            self.add_paths(filenames)

    def _choose_folder(self) -> None:
        directories = choose_paths(self, "Select a folder", directory=True)
        if directories:
            self.add_paths(directories)

    def _choose_output_directory(self) -> None:
        directories = choose_paths(
            self,
            "Select output directory",
            directory=True,
            initial=str(self._existing_output_directory() or ""),
        )
        if directories:
            self.output_directory.setText(str(directories[0]))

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
        self.resize(*_DEFAULT_SIZE)

    def _update_validation(self, *_args: object) -> None:
        output = self._existing_output_directory()
        if self.file_table.is_scanning:
            message = "Scanning selected files and folders…"
        elif self.file_table.valid_input_count == 0:
            message = "Add at least one readable PDF file."
        elif self.password_list.count == 0:
            message = "Add at least one password entry."
        elif output is None or not os.access(output, os.W_OK):
            message = "Choose an existing, writable output folder."
        else:
            message = "Ready to unlock."
        ready = message == "Ready to unlock."
        self.validation_label.setText(message)
        self.unlock_button.setEnabled(ready and not self._is_processing)
        self.open_output_button.setEnabled(
            output is not None and not self._is_processing
        )

    def _existing_output_directory(self) -> Path | None:
        output_text = self.output_directory.text()
        if not output_text:
            return None
        try:
            output = Path(output_text).expanduser()
            return (
                output if is_supported_local_path(output) and output.is_dir() else None
            )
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
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.progress_label.setText("Preparing batch…")
        self._set_processing(True)
        self.cancel_button.setFocus()
        self._workspace.verticalScrollBar().setValue(0)
        thread.start()

    def _set_processing(self, processing: bool) -> None:
        self._is_processing = processing
        for control in self._processing_controls:
            control.setEnabled(not processing)
        self.cancel_button.setEnabled(processing)
        self.cancel_button.setVisible(processing)
        self.progress_bar.setVisible(processing)
        self.progress_label.setVisible(processing)
        self.validation_label.setVisible(not processing)
        if not processing:
            self._update_queue_controls()
            self._update_validation()

    def _cancel_batch(self) -> None:
        token = self._cancellation_token
        if token is None or token.is_cancelled:
            return
        token.cancel()
        self.cancel_button.setEnabled(False)
        self.progress_label.setText("Cancelling after the current operation…")

    @Slot(int)
    def _on_batch_started(self, total: int) -> None:
        self.progress_bar.setRange(0, max(total, 1))
        self.progress_bar.setValue(0)
        if self.cancel_button.isEnabled():
            self.progress_label.setText(f"Processing 0 of {total} files")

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
        if self.cancel_button.isEnabled():
            self.progress_label.setText(f"Processing {completed} of {total} files")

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
        self.progress_label.show()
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
        self._show_plain_summary("Batch summary", message)

    def _show_plain_summary(self, title: str, message: str) -> None:
        dialog = QMessageBox(QMessageBox.Icon.Information, title, "", parent=self)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        dialog.setText(message)
        dialog.exec()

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
