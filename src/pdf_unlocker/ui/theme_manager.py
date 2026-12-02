"""Application palette and stylesheet management."""

from importlib.resources import files

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from pdf_unlocker.config.settings import SettingsStore, Theme

_LIGHT_COLORS = {
    QPalette.ColorRole.Window: "#f5f7fa",
    QPalette.ColorRole.WindowText: "#17212b",
    QPalette.ColorRole.Base: "#ffffff",
    QPalette.ColorRole.AlternateBase: "#edf1f5",
    QPalette.ColorRole.ToolTipBase: "#ffffff",
    QPalette.ColorRole.ToolTipText: "#17212b",
    QPalette.ColorRole.Text: "#17212b",
    QPalette.ColorRole.Button: "#e9eef4",
    QPalette.ColorRole.ButtonText: "#17212b",
    QPalette.ColorRole.Mid: "#758392",
    QPalette.ColorRole.BrightText: "#a12622",
    QPalette.ColorRole.Link: "#075fb5",
    QPalette.ColorRole.Highlight: "#1769aa",
    QPalette.ColorRole.HighlightedText: "#ffffff",
    QPalette.ColorRole.PlaceholderText: "#596875",
}

_DARK_COLORS = {
    QPalette.ColorRole.Window: "#20262d",
    QPalette.ColorRole.WindowText: "#e7edf3",
    QPalette.ColorRole.Base: "#171c21",
    QPalette.ColorRole.AlternateBase: "#252d35",
    QPalette.ColorRole.ToolTipBase: "#303943",
    QPalette.ColorRole.ToolTipText: "#f2f5f8",
    QPalette.ColorRole.Text: "#e7edf3",
    QPalette.ColorRole.Button: "#303943",
    QPalette.ColorRole.ButtonText: "#e7edf3",
    QPalette.ColorRole.Mid: "#8593a1",
    QPalette.ColorRole.BrightText: "#ff766c",
    QPalette.ColorRole.Link: "#76baff",
    QPalette.ColorRole.Highlight: "#256f9f",
    QPalette.ColorRole.HighlightedText: "#ffffff",
    QPalette.ColorRole.PlaceholderText: "#a5b1bd",
}


class ThemeManager:
    """Apply a fixed light/dark palette or defer to the platform appearance."""

    def __init__(
        self,
        application: QApplication,
        settings: SettingsStore,
    ) -> None:
        self._application = application
        self._settings = settings
        self._theme = settings.theme()
        self._style_hints = application.styleHints()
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
        if self._theme is Theme.SYSTEM:
            self._application.setPalette(QPalette())
        else:
            colors = _LIGHT_COLORS if self._theme is Theme.LIGHT else _DARK_COLORS
            palette = QPalette()
            for group in (
                QPalette.ColorGroup.Active,
                QPalette.ColorGroup.Inactive,
                QPalette.ColorGroup.Disabled,
            ):
                for role, color in colors.items():
                    palette.setColor(group, role, QColor(color))
            self._application.setPalette(palette)

        stylesheet = (
            files("pdf_unlocker")
            .joinpath("resources", "styles", "base.qss")
            .read_text(encoding="utf-8")
        )
        self._application.setStyleSheet(stylesheet)
