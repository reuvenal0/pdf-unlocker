"""Browse local paths without Qt or native file-dialog history."""

from pathlib import Path

from PySide6.QtCore import QDir, QModelIndex
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileSystemModel,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from pdf_unlocker.core.local_paths import is_supported_local_path


class PathDialog(QDialog):
    def __init__(
        self, parent: QWidget, title: str, *, directory: bool, initial: str
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 420)
        self.paths: list[str] = []
        self._directory = directory
        self._current = ""
        layout = QVBoxLayout(self)
        navigation = QHBoxLayout()
        up = QPushButton("Up", self)
        up.clicked.connect(self._go_up)
        navigation.addWidget(up)
        self._location = QLineEdit(self)
        self._location.setAccessibleName("Folder path")
        self._location.returnPressed.connect(self._enter_location)
        navigation.addWidget(self._location)
        go = QPushButton("Go", self)
        go.clicked.connect(self._enter_location)
        navigation.addWidget(go)
        layout.addLayout(navigation)

        self._model = QFileSystemModel(self)
        filters = (
            QDir.Filter.AllDirs
            | QDir.Filter.NoDotAndDotDot
            | QDir.Filter.Drives
            | QDir.Filter.Hidden
        )
        if not directory:
            filters |= QDir.Filter.Files
            self._model.setNameFilters(["*.pdf", "*.PDF"])
            self._model.setNameFilterDisables(False)
        self._model.setFilter(filters)
        self._tree = QTreeView(self)
        self._tree.setAccessibleName("Folders" if directory else "Folders and PDFs")
        self._tree.setModel(self._model)
        self._tree.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
            if directory
            else QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self._tree.activated.connect(self._activate)
        for column in (1, 2, 3):
            self._tree.hideColumn(column)
        layout.addWidget(self._tree)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        self._tree.selectionModel().selectionChanged.connect(self._update_selection)
        layout.addWidget(self._buttons)
        for button in (up, go, *self._buttons.buttons()):
            if isinstance(button, QPushButton):
                button.setAutoDefault(False)
        self._navigate(initial or QDir.homePath())

    def _navigate(self, location: str) -> None:
        if location and not is_supported_local_path(location):
            self._location.selectAll()
            return
        self._current = location
        self._location.setText(location)
        self._tree.setRootIndex(self._model.setRootPath(location))
        self._update_selection()

    def _enter_location(self) -> None:
        text = self._location.text()
        if not text or not is_supported_local_path(text):
            self._location.selectAll()
            return
        location = QDir.cleanPath(text)
        if QDir(location).exists():
            self._navigate(QDir(location).absolutePath())
        else:
            self._location.selectAll()

    def _go_up(self) -> None:
        if not self._current:
            return
        directory = QDir(self._current)
        self._navigate(directory.absolutePath() if directory.cdUp() else "")

    def _activate(self, index: QModelIndex) -> None:
        if self._model.isDir(index):
            self._navigate(self._model.filePath(index))
        elif not self._directory:
            self.accept()

    def _selection(self) -> list[str]:
        selected = self._tree.selectionModel().selectedRows()
        paths = [
            self._model.filePath(index)
            for index in selected
            if is_supported_local_path(self._model.filePath(index))
            and self._model.isDir(index) == self._directory
        ]
        if not paths and self._directory and self._current:
            return [self._current]
        return paths

    def _update_selection(self) -> None:
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            bool(self._selection())
        )

    def accept(self) -> None:
        paths = self._selection()
        if paths:
            self.paths = paths
            super().accept()


def choose_paths(
    parent: QWidget, title: str, *, directory: bool = False, initial: str = ""
) -> list[Path]:
    dialog = PathDialog(parent, title, directory=directory, initial=initial)
    try:
        return [Path(path) for path in dialog.paths] if dialog.exec() else []
    finally:
        dialog.deleteLater()
