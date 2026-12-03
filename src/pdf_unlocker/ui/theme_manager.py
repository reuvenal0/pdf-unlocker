"""Application palette and stylesheet management."""

from importlib.resources import files
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from pdf_unlocker.config.settings import SettingsStore, Theme

_LIGHT_COLORS = {
    "canvas": "#f4f5fa",
    "surface": "#ffffff",
    "raised": "#f7f8fc",
    "input": "#ffffff",
    "text": "#161a2c",
    "muted": "#535c74",
    "disabled_text": "#697287",
    "disabled_fill": "#ebedf5",
    "border": "#dce0ec",
    "control_border": "#9ca5bf",
    "focus": "#4f46d5",
    "accent_text": "#4338bd",
    "primary": "#4f46d5",
    "primary_hover": "#4037ba",
    "primary_pressed": "#352d9d",
    "tint": "#eceafd",
    "drop": "#f6f5ff",
    "drop_border": "#8a84ca",
    "selection": "#e8e5fd",
    "error": "#a22d42",
    "scroll_thumb": "#a8b0c8",
}

_DARK_COLORS = {
    "canvas": "#111321",
    "surface": "#1b1e30",
    "raised": "#23263b",
    "input": "#171a2a",
    "text": "#f2f3fc",
    "muted": "#b2bbd4",
    "disabled_text": "#8f99b5",
    "disabled_fill": "#2a2e45",
    "border": "#343955",
    "control_border": "#687397",
    "focus": "#aaa2ff",
    "accent_text": "#c2bdff",
    "primary": "#6555dc",
    "primary_hover": "#6a5ade",
    "primary_pressed": "#5547bc",
    "tint": "#34305a",
    "drop": "#22243d",
    "drop_border": "#7772b4",
    "selection": "#373369",
    "error": "#ffa0ad",
    "scroll_thumb": "#6b7395",
}

_PALETTE_ROLES = {
    QPalette.ColorRole.Window: "canvas",
    QPalette.ColorRole.WindowText: "text",
    QPalette.ColorRole.Base: "input",
    QPalette.ColorRole.AlternateBase: "tint",
    QPalette.ColorRole.ToolTipBase: "surface",
    QPalette.ColorRole.ToolTipText: "text",
    QPalette.ColorRole.Text: "text",
    QPalette.ColorRole.Button: "raised",
    QPalette.ColorRole.ButtonText: "text",
    QPalette.ColorRole.Mid: "control_border",
    QPalette.ColorRole.BrightText: "error",
    QPalette.ColorRole.Link: "accent_text",
    QPalette.ColorRole.Highlight: "selection",
    QPalette.ColorRole.HighlightedText: "text",
    QPalette.ColorRole.PlaceholderText: "muted",
}


class ThemeManager:
    """Apply the workspace palette and follow OS appearance in System mode."""

    def __init__(self, application: QApplication, settings: SettingsStore) -> None:
        self._application = application
        self._settings = settings
        self._theme = settings.theme()
        self._style_hints = application.styleHints()
        self._stylesheet = Template(
            files("pdf_unlocker")
            .joinpath("resources", "styles", "base.qss")
            .read_text(encoding="utf-8")
        )
        self._style_hints.colorSchemeChanged.connect(self._system_appearance_changed)
        self._apply()

    @property
    def theme(self) -> Theme:
        return self._theme

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self._settings.set_theme(theme)
        self._apply()

    def _system_appearance_changed(self, *_args: object) -> None:
        if self._theme is Theme.SYSTEM:
            self._apply()

    def _apply(self) -> None:
        dark = self._theme is Theme.DARK or (
            self._theme is Theme.SYSTEM
            and self._style_hints.colorScheme() is Qt.ColorScheme.Dark
        )
        colors = _DARK_COLORS if dark else _LIGHT_COLORS
        palette = QPalette()
        for role, name in _PALETTE_ROLES.items():
            palette.setColor(role, QColor(colors[name]))
        for role in (
            QPalette.ColorRole.WindowText,
            QPalette.ColorRole.ButtonText,
            QPalette.ColorRole.Text,
        ):
            palette.setColor(
                QPalette.ColorGroup.Disabled, role, QColor(colors["disabled_text"])
            )
        self._application.setPalette(palette)
        self._application.setStyleSheet(self._stylesheet.substitute(colors))
