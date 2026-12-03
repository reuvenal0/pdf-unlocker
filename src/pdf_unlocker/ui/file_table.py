"""File list widget backed by the Qt-independent discovery service."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from pdf_unlocker.core.discovery import discover_pdfs
from pdf_unlocker.models import FileStatus


@dataclass(frozen=True, slots=True)
class _FileRow:
    path: Path
    status: FileStatus
    error: str | None = None
    processable: bool = True


def _path_key(path: Path) -> str:
    try:
        resolved = path.resolve(strict=False)
    except (OSError, RuntimeError):
        resolved = path.absolute()
    return os.path.normcase(str(resolved))


class FileTableWidget(QTableWidget):
    """Show discovered inputs and isolated discovery errors."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, 4, parent)
        self.setObjectName("fileTable")
        self.setHorizontalHeaderLabels(["File name", "Size", "Status", ""])
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.setMinimumHeight(150)

        self._inputs: list[Path] = []
        self._excluded: set[str] = set()
        self._recursive = False
        self._valid_keys: set[str] = set()
        self._row_by_key: dict[str, int] = {}
        self._path_by_key: dict[str, Path] = {}
        self._statuses: dict[str, tuple[FileStatus, str | None]] = {}
        self._listed_paths: tuple[Path, ...] = ()

    @property
    def valid_input_count(self) -> int:
        return len(self._valid_keys)

    @property
    def input_paths(self) -> tuple[Path, ...]:
        return self._listed_paths

    def add_inputs(self, paths: list[Path], *, recursive: bool) -> None:
        self._inputs.extend(paths)
        for path in paths:
            self._excluded.discard(_path_key(path))
        self._recursive = recursive
        self._refresh()

    def set_recursive(self, recursive: bool) -> None:
        self._recursive = recursive
        self._refresh()

    def clear_inputs(self) -> None:
        self._inputs.clear()
        self._excluded.clear()
        self._valid_keys.clear()
        self._row_by_key.clear()
        self._path_by_key.clear()
        self._statuses.clear()
        self._listed_paths = ()
        self.setRowCount(0)

    def remove_selected(self) -> None:
        rows = {index.row() for index in self.selectionModel().selectedRows()}
        for row in rows:
            item = self.item(row, 0)
            if item is not None:
                path = Path(cast(str, item.data(Qt.ItemDataRole.UserRole)))
                self._excluded.add(_path_key(path))
        self._refresh()

    def _remove_path(self, path: Path) -> None:
        self._excluded.add(_path_key(path))
        self._refresh()

    def set_status(
        self,
        path: Path,
        status: FileStatus,
        error: str | None = None,
    ) -> None:
        key = _path_key(path)
        row = self._row_by_key.get(key)
        if row is None:
            return
        self._statuses[key] = (status, error)
        self._display_status(row, path, status, error)

    def reset_statuses(self) -> None:
        for key, row in self._row_by_key.items():
            path = self._path_by_key[key]
            self._statuses[key] = (FileStatus.PENDING, None)
            self._display_status(row, path, FileStatus.PENDING, None)

    def reset_processing_statuses(self) -> None:
        for key, row in self._row_by_key.items():
            status, _error = self._statuses.get(key, (FileStatus.PENDING, None))
            if status is FileStatus.PROCESSING:
                path = self._path_by_key[key]
                self._statuses[key] = (FileStatus.PENDING, None)
                self._display_status(row, path, FileStatus.PENDING, None)

    def _refresh(self) -> None:
        discovered = discover_pdfs(self._inputs, recursive=self._recursive)
        rows = [
            _FileRow(path, FileStatus.PENDING)
            for path in discovered.files
            if _path_key(path) not in self._excluded
        ]
        rows.extend(
            _FileRow(result.source, result.status, result.error, processable=False)
            for result in discovered.errors
            if _path_key(result.source) not in self._excluded
        )
        self._listed_paths = tuple(row.path for row in rows)

        self._valid_keys = {_path_key(row.path) for row in rows if row.processable}
        self._statuses = {
            key: value
            for key, value in self._statuses.items()
            if key in self._valid_keys
        }
        self._row_by_key.clear()
        self._path_by_key.clear()
        self.setRowCount(0)
        for file_row in rows:
            row = self.rowCount()
            self.insertRow(row)

            name_item = QTableWidgetItem(file_row.path.name or str(file_row.path))
            name_item.setData(Qt.ItemDataRole.UserRole, str(file_row.path))
            tooltip = str(file_row.path)
            if file_row.error:
                tooltip = f"{tooltip}\n{file_row.error}"
            name_item.setToolTip(tooltip)
            self.setItem(row, 0, name_item)

            try:
                size = f"{file_row.path.stat().st_size:,} bytes"
            except OSError:
                size = "Unavailable"
            size_item = QTableWidgetItem(size)
            size_item.setToolTip(str(file_row.path))
            self.setItem(row, 1, size_item)

            key = _path_key(file_row.path)
            if file_row.processable:
                self._row_by_key[key] = row
                self._path_by_key[key] = file_row.path
                status, error = self._statuses.get(
                    key,
                    (file_row.status, file_row.error),
                )
                self._statuses[key] = (status, error)
            else:
                status, error = file_row.status, file_row.error
            self._display_status(row, file_row.path, status, error)

            remove_button = QPushButton("Remove")
            remove_button.setAccessibleName(f"Remove {file_row.path.name}")
            remove_button.clicked.connect(
                lambda _checked=False, path=file_row.path: self._remove_path(path)
            )
            self.setCellWidget(row, 3, remove_button)

    def _display_status(
        self,
        row: int,
        path: Path,
        status: FileStatus,
        error: str | None,
    ) -> None:
        status_item = self.item(row, 2)
        if status_item is None:
            status_item = QTableWidgetItem()
            self.setItem(row, 2, status_item)
        status_item.setText(status.value.replace("_", " ").title())
        status_item.setData(Qt.ItemDataRole.UserRole, status)
        status_item.setToolTip(error or str(path))
