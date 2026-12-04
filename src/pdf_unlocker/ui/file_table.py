"""Display an asynchronously discovered selection of PDFs."""

import os
from html import escape
from pathlib import Path

from PySide6.QtCore import (
    QLocale,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QRunnable,
    Qt,
    QThreadPool,
    Signal,
    Slot,
)
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QHeaderView,
    QPushButton,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from pdf_unlocker.core.discovery import DiscoveredFile, DiscoveryResult, discover_pdfs
from pdf_unlocker.models import FileStatus, ProcessingResult


def _tooltip(text: str) -> str:
    if "<" not in text:
        return text
    return "<qt>" + escape(text).replace("\n", "<br>") + "</qt>"


_WARNING_ROLE = Qt.ItemDataRole.UserRole + 1


class _StatusDelegate(QStyledItemDelegate):
    """Keep status text semantic and recolor it from the current theme."""

    def initStyleOption(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> None:
        super().initStyleOption(option, index)
        status = index.data(Qt.ItemDataRole.UserRole)
        palette = option.palette
        dark = palette.color(QPalette.ColorRole.Window).lightness() < 128
        if index.data(_WARNING_ROLE):
            color = QColor("#f4c57c" if dark else "#885215")
        elif status in (FileStatus.UNLOCKED, FileStatus.ALREADY_UNLOCKED):
            color = QColor("#8bddb8" if dark else "#146547")
        elif status == FileStatus.PROCESSING:
            color = palette.color(QPalette.ColorRole.Link)
        elif status in (FileStatus.PENDING, FileStatus.CANCELLED):
            color = palette.color(QPalette.ColorRole.PlaceholderText)
        else:
            color = palette.color(QPalette.ColorRole.BrightText)
        palette.setColor(QPalette.ColorRole.Text, color)
        option.palette = palette


class _ScanSignals(QObject):
    completed = Signal(int, object)


class _Scan(QRunnable):
    def __init__(self, generation: int, inputs: tuple[Path, ...], recursive: bool):
        super().__init__()
        self.generation = generation
        self.inputs = inputs
        self.recursive = recursive
        self.signals = _ScanSignals()

    def run(self) -> None:
        try:
            result = discover_pdfs(self.inputs, recursive=self.recursive)
        except Exception:
            result = DiscoveryResult(
                (),
                tuple(
                    ProcessingResult(
                        source=path,
                        destination=None,
                        status=FileStatus.IO_ERROR,
                        error="Unable to scan the selected input.",
                    )
                    for path in self.inputs
                ),
            )
        self.signals.completed.emit(self.generation, result)


class FileTableWidget(QTableWidget):
    """Show the exact selection and discovery errors that a batch will receive."""

    selection_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, 5, parent)
        self.setObjectName("fileTable")
        self.setAccessibleName("Document queue")
        self.setHorizontalHeaderLabels(["File name", "Size", "Status", "Output", ""])
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.setTabKeyNavigation(False)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(38)
        self.setItemDelegateForColumn(2, _StatusDelegate(self))
        header = self.horizontalHeader()
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in ((2, 128), (3, 104)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            self.setColumnWidth(column, width)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(4, 38)
        self.setMinimumHeight(150)

        self._inputs: list[Path] = []
        self._excluded: set[Path] = set()
        self._recursive = False
        self._generation = 0
        self._scan_running = False
        self._scanning = False
        self._paths: list[Path] = []
        self._row_by_path: dict[Path, int] = {}
        self._files: dict[Path, DiscoveredFile] = {}
        self._errors: dict[Path, ProcessingResult] = {}
        self._results: dict[Path, ProcessingResult] = {}

    @property
    def is_scanning(self) -> bool:
        return self._scanning

    @property
    def has_inputs(self) -> bool:
        return bool(self._inputs)

    @property
    def valid_input_count(self) -> int:
        return len(self._files)

    @property
    def input_paths(self) -> tuple[Path, ...]:
        return tuple(self._paths)

    def snapshot(self) -> DiscoveryResult:
        return DiscoveryResult(
            tuple(self._files.values()), tuple(self._errors.values())
        )

    def add_inputs(self, paths: list[Path], *, recursive: bool) -> None:
        paths = [Path(os.path.abspath(path)) for path in paths]
        self._inputs = list(dict.fromkeys([*self._inputs, *paths]))
        self._excluded.difference_update(paths)
        self._recursive = recursive
        self._request_scan()

    def set_recursive(self, recursive: bool) -> None:
        self._recursive = recursive
        self._request_scan()

    def clear_inputs(self) -> None:
        self._generation += 1
        self._scanning = False
        self._inputs.clear()
        self._excluded.clear()
        self._results.clear()
        self._replace_rows(DiscoveryResult((), ()))
        self.selection_changed.emit()

    def remove_selected(self) -> None:
        self._remove_rows(
            {index.row() for index in self.selectionModel().selectedRows()}
        )

    def _remove_rows(self, rows: set[int]) -> None:
        for row in sorted(rows, reverse=True):
            path = self._paths.pop(row)
            self._excluded.add(path)
            self._files.pop(path, None)
            self._errors.pop(path, None)
            self._results.pop(path, None)
            self.removeRow(row)
        self._row_by_path = {path: row for row, path in enumerate(self._paths)}
        self.selection_changed.emit()

    def set_status(self, path: Path, status: FileStatus) -> None:
        self.set_result(ProcessingResult(path, None, status))

    def set_result(self, result: ProcessingResult) -> None:
        row = self._row_by_path.get(result.source)
        if row is not None:
            self._results[result.source] = result
            self._display_result(row, result)

    def reset_statuses(self) -> None:
        for path in self._files:
            self.set_status(path, FileStatus.PENDING)

    def reset_processing_statuses(self) -> None:
        for path, result in self._results.items():
            if result.status is FileStatus.PROCESSING:
                self.set_status(path, FileStatus.PENDING)

    def _request_scan(self) -> None:
        self._generation += 1
        self._scanning = bool(self._inputs)
        if self._scanning and not self._scan_running:
            self._start_scan()
        self.selection_changed.emit()

    def _start_scan(self) -> None:
        self._scan_running = True
        task = _Scan(self._generation, tuple(self._inputs), self._recursive)
        task.signals.completed.connect(
            self._scan_completed, Qt.ConnectionType.QueuedConnection
        )
        QThreadPool.globalInstance().start(task)

    @Slot(int, object)
    def _scan_completed(self, generation: int, result: DiscoveryResult) -> None:
        self._scan_running = False
        if generation != self._generation:
            if self._scanning:
                self._start_scan()
            return
        self._scanning = False
        self._replace_rows(result)
        self.selection_changed.emit()

    def _replace_rows(self, discovery: DiscoveryResult) -> None:
        previous_files = self._files
        self._files = {
            entry.path: entry
            for entry in discovery.entries
            if entry.path not in self._excluded
        }
        self._errors = {
            error.source: error
            for error in discovery.errors
            if error.source not in self._excluded and error.source not in self._files
        }
        self._results = {
            path: result
            for path, result in self._results.items()
            if path in self._files
            and path in previous_files
            and previous_files[path].matches(self._files[path].details)
        }
        self._paths = [*self._files, *self._errors]
        self._row_by_path = {path: row for row, path in enumerate(self._paths)}
        self.setRowCount(0)
        self.setRowCount(len(self._paths))
        for row, path in enumerate(self._paths):
            name = QTableWidgetItem(path.name or str(path))
            name.setData(Qt.ItemDataRole.UserRole, str(path))
            name.setToolTip(_tooltip(str(path)))
            self.setItem(row, 0, name)
            entry = self._files.get(path)
            size = QTableWidgetItem(
                QLocale().formattedDataSize(entry.details.st_size) if entry else "—"
            )
            if entry is not None:
                size.setToolTip(f"{entry.details.st_size:,} bytes")
            self.setItem(row, 1, size)
            result = self._errors.get(path) or self._results.get(path)
            self._display_result(
                row, result or ProcessingResult(path, None, FileStatus.PENDING)
            )

            remove = QPushButton("×")
            remove.setObjectName("removeFileButton")
            remove.setProperty("quiet", True)
            remove.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            remove.setAccessibleName(f"Remove {path.name}")
            remove.setToolTip(_tooltip(f"Remove {path.name}"))
            remove.clicked.connect(
                lambda _checked=False, selected=path: self._remove_rows(
                    {self._row_by_path[selected]}
                )
            )
            self.setCellWidget(row, 4, remove)

    def _display_result(self, row: int, result: ProcessingResult) -> None:
        status = QTableWidgetItem(result.status.value.replace("_", " ").title())
        status.setData(Qt.ItemDataRole.UserRole, result.status)
        status.setData(_WARNING_ROLE, result.warning is not None)
        if result.warning:
            status.setText(f"{status.text()} (warning)")
        details = [text for text in (result.error, result.warning) if text]
        status.setToolTip(
            _tooltip("\n".join([status.text(), *(details or [str(result.source)])]))
        )
        self.setItem(row, 2, status)
        output = QTableWidgetItem(result.destination.name if result.destination else "")
        if result.destination is not None:
            output.setToolTip(_tooltip(str(result.destination)))
        self.setItem(row, 3, output)
