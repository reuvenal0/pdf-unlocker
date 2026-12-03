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

    @property
    def valid_input_count(self) -> int:
        return sum(
            item is not None
            and item.data(Qt.ItemDataRole.UserRole) == FileStatus.PENDING
            for row in range(self.rowCount())
            if (item := self.item(row, 2)) is not None
        )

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

    def _refresh(self) -> None:
        discovered = discover_pdfs(self._inputs, recursive=self._recursive)
        rows = [
            _FileRow(path, FileStatus.PENDING)
            for path in discovered.files
            if _path_key(path) not in self._excluded
        ]
        rows.extend(
            _FileRow(result.source, result.status, result.error)
            for result in discovered.errors
            if _path_key(result.source) not in self._excluded
        )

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

            status_item = QTableWidgetItem(
                file_row.status.value.replace("_", " ").title()
            )
            status_item.setData(Qt.ItemDataRole.UserRole, file_row.status)
            if file_row.error:
                status_item.setToolTip(file_row.error)
            self.setItem(row, 2, status_item)

            remove_button = QPushButton("Remove")
            remove_button.setAccessibleName(f"Remove {file_row.path.name}")
            remove_button.clicked.connect(
                lambda _checked=False, path=file_row.path: self._remove_path(path)
            )
            self.setCellWidget(row, 3, remove_button)
