"""Session-only password entry and management widget."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class _PasswordRow(QWidget):
    remove_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.editor = QLineEdit(self)
        self.editor.setObjectName("passwordInput")
        self.editor.setEchoMode(QLineEdit.EchoMode.Password)
        self.editor.setAccessibleName("Password")
        layout.addWidget(self.editor, 1)

        self.visibility_button = QPushButton("Show", self)
        self.visibility_button.setCheckable(True)
        self.visibility_button.setAccessibleName("Show password")
        self.visibility_button.toggled.connect(self._set_visible)
        layout.addWidget(self.visibility_button)

        self.remove_button = QPushButton("Remove", self)
        self.remove_button.setAccessibleName("Remove password")
        self.remove_button.clicked.connect(
            lambda _checked=False: self.remove_requested.emit()
        )
        layout.addWidget(self.remove_button)

    def _set_visible(self, visible: bool) -> None:
        self.editor.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        )
        self.visibility_button.setText("Hide" if visible else "Show")
        self.visibility_button.setAccessibleName(
            "Hide password" if visible else "Show password"
        )


class PasswordListWidget(QWidget):
    """Editable password entries whose values are never written to settings."""

    passwords_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("passwordList")
        self._rows: list[_PasswordRow] = []

        layout = QVBoxLayout(self)
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setAccessibleName("Password entries")
        entries = QWidget()
        self._rows_layout = QVBoxLayout(entries)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.addStretch()
        self._scroll.setWidget(entries)
        self._scroll.setVisible(False)
        layout.addWidget(self._scroll)

        controls = QHBoxLayout()
        self.add_button = QPushButton("Add Password", self)
        self.add_button.setObjectName("addPasswordButton")
        self.add_button.clicked.connect(self.add_password)
        controls.addWidget(self.add_button)

        self.clear_button = QPushButton("Clear Passwords", self)
        self.clear_button.clicked.connect(self.clear_passwords)
        controls.addWidget(self.clear_button)
        controls.addStretch(1)
        layout.addLayout(controls)

        note = QLabel("Passwords stay in this session and are never saved.", self)
        note.setWordWrap(True)
        layout.addWidget(note)

    @property
    def count(self) -> int:
        return len(self._rows)

    def passwords(self) -> tuple[str, ...]:
        """Return exact entered values, preserving empty and whitespace values."""
        return tuple(row.editor.text() for row in self._rows)

    def add_password(self) -> None:
        row = _PasswordRow(self)
        row.remove_requested.connect(
            lambda password_row=row: self._remove_row(password_row)
        )
        row.editor.textChanged.connect(self.passwords_changed)
        self._rows.append(row)
        self._rows_layout.insertWidget(len(self._rows) - 1, row)
        self._resize_entries()
        self.passwords_changed.emit()

    def clear_passwords(self) -> None:
        for row in tuple(self._rows):
            self._remove_row(row)

    def _remove_row(self, row: _PasswordRow) -> None:
        if row not in self._rows:
            return
        self._rows.remove(row)
        self._rows_layout.removeWidget(row)
        row.editor.setEchoMode(QLineEdit.EchoMode.Password)
        row.editor.setText("")
        row.hide()
        row.deleteLater()
        self._resize_entries()
        self.passwords_changed.emit()

    def _resize_entries(self) -> None:
        self._scroll.setVisible(bool(self._rows))
        height = self._rows_layout.sizeHint().height() + 2 * self._scroll.frameWidth()
        self._scroll.setFixedHeight(min(height, 128))
