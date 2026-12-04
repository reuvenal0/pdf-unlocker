"""Session-only password entry and management widget."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class _PasswordRow(QWidget):
    remove_requested = Signal()

    def __init__(self, index: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.setColumnStretch(1, 1)

        self.index_label = QLabel(self)
        self.index_label.setObjectName("passwordIndex")
        layout.addWidget(self.index_label, 0, 0, 2, 1)

        self.editor = QLineEdit(self)
        self.editor.setObjectName("passwordInput")
        self.editor.setEchoMode(QLineEdit.EchoMode.Password)
        self.editor.setPlaceholderText("Password")
        self._preview = QLabel(self)
        self._preview.setTextFormat(Qt.TextFormat.PlainText)
        self._preview.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self._preview.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self._password_display = QStackedWidget(self)
        self._password_display.addWidget(self.editor)
        self._password_display.addWidget(self._preview)
        layout.addWidget(self._password_display, 0, 1)

        self.nickname = QLineEdit(self)
        self.nickname.setObjectName("passwordNickname")
        self.nickname.setPlaceholderText("Nickname (optional)")
        layout.addWidget(self.nickname, 1, 1)

        self.visibility_button = QPushButton("Show", self)
        self.visibility_button.setProperty("quiet", True)
        self.visibility_button.setCheckable(True)
        self.visibility_button.toggled.connect(self._set_visible)
        layout.addWidget(self.visibility_button, 0, 2, 2, 1)

        self.remove_button = QPushButton("Remove", self)
        self.remove_button.setProperty("quiet", True)
        self.remove_button.clicked.connect(
            lambda _checked=False: self.remove_requested.emit()
        )
        layout.addWidget(self.remove_button, 0, 3, 2, 1)
        self.set_index(index)

    def set_index(self, index: int) -> None:
        self._index = index
        self.index_label.setText(f"{index}.")
        self.editor.setAccessibleName(f"Password {index}")
        self.nickname.setAccessibleName(f"Nickname for password {index} (optional)")
        self.remove_button.setAccessibleName(f"Remove password {index}")
        self._update_visibility_button()

    def _set_visible(self, visible: bool) -> None:
        self._preview.setText(self.editor.text() if visible else "")
        self._password_display.setCurrentWidget(
            self._preview if visible else self.editor
        )
        self._update_visibility_button()

    def _update_visibility_button(self) -> None:
        action = "Hide" if self.visibility_button.isChecked() else "Show"
        self.visibility_button.setText(action)
        self.visibility_button.setAccessibleName(f"{action} password {self._index}")


class PasswordListWidget(QWidget):
    """Editable password entries whose values are never written to settings."""

    passwords_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("passwordList")
        self._rows: list[_PasswordRow] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self._scroll = QScrollArea(self)
        self._scroll.setObjectName("passwordEntries")
        self._scroll.viewport().setObjectName("passwordViewport")
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setAccessibleName("Password entries")
        entries = QWidget()
        entries.setObjectName("passwordRows")
        self._rows_layout = QVBoxLayout(entries)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(6)
        self._rows_layout.addStretch()
        self._scroll.setWidget(entries)
        self._scroll.setVisible(False)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.add_button = QPushButton("Add Password", self)
        self.add_button.setObjectName("addPasswordButton")
        self.add_button.clicked.connect(self.add_password)
        controls.addWidget(self.add_button)

        self.clear_button = QPushButton("Clear Passwords", self)
        self.clear_button.setProperty("quiet", True)
        self.clear_button.setEnabled(False)
        self.clear_button.clicked.connect(self.clear_passwords)
        controls.addWidget(self.clear_button)

        controls.addStretch(1)
        layout.addLayout(controls)
        layout.addWidget(self._scroll)

        note = QLabel("Passwords and nicknames are never saved.", self)
        note.setObjectName("secondaryText")
        note.setWordWrap(True)
        layout.addWidget(note)

    @property
    def count(self) -> int:
        return len(self._rows)

    def passwords(self) -> tuple[str, ...]:
        """Return exact entered values, preserving empty and whitespace values."""
        return tuple(row.editor.text() for row in self._rows)

    def add_password(self) -> None:
        previous = self._rows[-1].remove_button if self._rows else self.clear_button
        row = _PasswordRow(len(self._rows) + 1, self)
        row.remove_requested.connect(
            lambda password_row=row: self._remove_row(password_row)
        )
        row.editor.textChanged.connect(self.passwords_changed)
        self._rows.append(row)
        self._rows_layout.insertWidget(len(self._rows) - 1, row)
        row.show()
        self._resize_entries()
        QWidget.setTabOrder(previous, row.editor)
        QWidget.setTabOrder(row.editor, row.nickname)
        QWidget.setTabOrder(row.nickname, row.visibility_button)
        QWidget.setTabOrder(row.visibility_button, row.remove_button)
        row.editor.setFocus()
        self._scroll.ensureWidgetVisible(row, 0, 0)
        self.passwords_changed.emit()

    def clear_passwords(self) -> None:
        for row in reversed(self._rows.copy()):
            self._remove_row(row)

    def _remove_row(self, row: _PasswordRow) -> None:
        if row not in self._rows:
            return
        offset = self._rows.index(row)
        self._rows.pop(offset)
        self._rows_layout.removeWidget(row)
        row.editor.textChanged.disconnect(self.passwords_changed)
        row.visibility_button.setChecked(False)
        row.editor.setText("")
        row.nickname.setText("")
        row.hide()
        row.deleteLater()
        for index, remaining in enumerate(self._rows[offset:], start=offset + 1):
            remaining.set_index(index)
        self._resize_entries()
        self.passwords_changed.emit()

    def _resize_entries(self) -> None:
        self._scroll.setVisible(bool(self._rows))
        self.clear_button.setEnabled(bool(self._rows))
        height = self._rows_layout.sizeHint().height() + 2 * self._scroll.frameWidth()
        self._scroll.setFixedHeight(min(height, 160))
