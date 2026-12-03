"""Tests for session-only password controls."""

from PySide6.QtWidgets import QLineEdit, QPushButton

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
        if button.accessibleName() == "Show password"
    )
    show_button.click()
    assert row.echoMode() is QLineEdit.EchoMode.Normal
    assert show_button.text() == "Hide"

    remove_button = next(
        button
        for button in widget.findChildren(QPushButton)
        if button.accessibleName() == "Remove password"
    )
    remove_button.click()
    assert widget.passwords() == ()


def test_password_clear_erases_values(qtbot) -> None:
    widget = PasswordListWidget()
    qtbot.addWidget(widget)
    widget.add_password()
    row = widget.findChild(QLineEdit, "passwordInput")
    assert row is not None
    row.setText("session-only")
    show_button = next(
        button
        for button in widget.findChildren(QPushButton)
        if button.accessibleName() == "Show password"
    )
    show_button.click()
    assert row.echoMode() is QLineEdit.EchoMode.Normal

    widget.clear_passwords()

    assert widget.passwords() == ()
    assert row.text() == ""
    assert row.echoMode() is QLineEdit.EchoMode.Password
    row.undo()
    assert row.text() == ""
