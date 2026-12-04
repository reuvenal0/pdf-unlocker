"""Tests for session-only password controls."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton, QScrollArea

from pdf_unlocker.ui.password_list import PasswordListWidget


def test_passwords_are_hidden_editable_and_removable(qtbot) -> None:
    widget = PasswordListWidget()
    qtbot.addWidget(widget)

    widget.add_button.click()
    row = widget.findChild(QLineEdit, "passwordInput")
    assert row is not None
    assert row.echoMode() is QLineEdit.EchoMode.Password

    row.setText("  keep spaces  ")
    assert widget.passwords() == ("  keep spaces  ",)

    show_button = next(
        button
        for button in widget.findChildren(QPushButton)
        if button.accessibleName() == "Show password 1"
    )
    show_button.click()
    assert row.echoMode() is QLineEdit.EchoMode.Password
    preview = widget._rows[0]._preview
    assert preview.text() == row.text()
    assert preview.textFormat() is Qt.TextFormat.PlainText
    assert preview.textInteractionFlags() == Qt.TextInteractionFlag.NoTextInteraction
    assert show_button.text() == "Hide"

    remove_button = next(
        button
        for button in widget.findChildren(QPushButton)
        if button.accessibleName() == "Remove password 1"
    )
    remove_button.click()
    assert widget.passwords() == ()


def test_password_clear_erases_values(qtbot) -> None:
    widget = PasswordListWidget()
    qtbot.addWidget(widget)
    widget.add_password()
    row = widget.findChild(QLineEdit, "passwordInput")
    nickname = widget.findChild(QLineEdit, "passwordNickname")
    assert row is not None and nickname is not None
    row.setText("session-only")
    qtbot.keyClicks(nickname, "office copy")
    show_button = next(
        button
        for button in widget.findChildren(QPushButton)
        if button.accessibleName() == "Show password 1"
    )
    show_button.click()
    assert row.echoMode() is QLineEdit.EchoMode.Password
    preview = widget._rows[0]._preview
    assert preview.text() == row.text()
    assert preview.textFormat() is Qt.TextFormat.PlainText
    assert preview.textInteractionFlags() == Qt.TextInteractionFlag.NoTextInteraction

    widget.clear_passwords()

    assert widget.passwords() == ()
    assert row.text() == ""
    assert preview.text() == ""
    assert row.echoMode() is QLineEdit.EchoMode.Password
    row.undo()
    assert row.text() == ""
    assert nickname.text() == ""
    nickname.undo()
    assert nickname.text() == ""


def test_password_indices_follow_attempt_order_when_a_row_is_removed(qtbot) -> None:
    widget = PasswordListWidget()
    qtbot.addWidget(widget)
    for _ in range(3):
        widget.add_password()

    indices = widget.findChildren(QLabel, "passwordIndex")
    passwords = widget.findChildren(QLineEdit, "passwordInput")
    nicknames = widget.findChildren(QLineEdit, "passwordNickname")
    assert [label.text() for label in indices] == ["1.", "2.", "3."]
    passwords[0].setText("  exact  ")
    passwords[1].setText("to remove")
    nicknames[2].setText("An empty password")
    assert widget.passwords() == ("  exact  ", "to remove", "")

    buttons = {
        button.accessibleName(): button for button in widget.findChildren(QPushButton)
    }
    show_last = buttons["Show password 3"]
    show_last.click()
    buttons["Remove password 2"].click()

    assert widget.passwords() == ("  exact  ", "")
    assert indices[2].text() == "2."
    assert passwords[2].accessibleName() == "Password 2"
    assert nicknames[2].text() == "An empty password"
    assert nicknames[2].accessibleName() == "Nickname for password 2 (optional)"
    assert show_last.accessibleName() == "Hide password 2"
    widget.add_password()
    assert widget.findChildren(QLabel, "passwordIndex")[-1].text() == "3."


def test_password_entries_grow_then_scroll(qtbot) -> None:
    widget = PasswordListWidget()
    qtbot.addWidget(widget)
    widget.show()
    scroll = widget.findChild(QScrollArea, "passwordEntries")
    assert scroll is not None

    widget.add_password()
    first_height = scroll.height()
    widget.add_password()
    qtbot.waitUntil(lambda: scroll.height() > first_height)
    assert scroll.verticalScrollBar().maximum() == 0

    for _ in range(6):
        widget.add_password()
    qtbot.waitUntil(lambda: scroll.verticalScrollBar().maximum() > 0)
    assert scroll.height() <= 160
    assert widget.count == 8
