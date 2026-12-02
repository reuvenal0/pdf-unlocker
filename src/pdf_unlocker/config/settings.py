"""Persistent storage for non-secret user preferences."""

from enum import StrEnum

from PySide6.QtCore import QByteArray, QSettings


class Theme(StrEnum):
    """Supported application appearance modes."""

    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class SettingsStore:
    """Persist only preferences that are safe to retain between sessions."""

    _THEME_KEY = "preferences/theme"
    _RECURSIVE_KEY = "preferences/recursive"
    _GEOMETRY_KEY = "window/geometry"

    def __init__(self, settings: QSettings | None = None) -> None:
        self._settings = settings if settings is not None else QSettings()

    def theme(self) -> Theme:
        """Return the saved theme, falling back safely for invalid settings."""
        value = self._settings.value(self._THEME_KEY, Theme.SYSTEM.value)
        if not isinstance(value, str):
            return Theme.SYSTEM
        try:
            return Theme(value)
        except ValueError:
            return Theme.SYSTEM

    def set_theme(self, theme: Theme) -> None:
        self._settings.setValue(self._THEME_KEY, theme.value)

    def recursive_scan(self) -> bool:
        value = self._settings.value(self._RECURSIVE_KEY, False, type=bool)
        return value if isinstance(value, bool) else False

    def set_recursive_scan(self, recursive: bool) -> None:
        self._settings.setValue(self._RECURSIVE_KEY, recursive)

    def window_geometry(self) -> QByteArray | None:
        value = self._settings.value(self._GEOMETRY_KEY)
        return value if isinstance(value, QByteArray) else None

    def set_window_geometry(self, geometry: QByteArray) -> None:
        self._settings.setValue(self._GEOMETRY_KEY, geometry)

    def reset(self) -> None:
        """Remove all saved preferences, including future non-secret keys."""
        self._settings.clear()
        self._settings.sync()
