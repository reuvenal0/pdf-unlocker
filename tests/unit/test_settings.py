"""Tests for persisted non-secret application preferences."""

from PySide6.QtCore import QByteArray, QSettings

from pdf_unlocker.config.settings import SettingsStore, Theme


def test_settings_persist_only_allowed_preferences(tmp_path) -> None:
    settings = QSettings(str(tmp_path / "preferences.ini"), QSettings.Format.IniFormat)
    store = SettingsStore(settings)
    geometry = QByteArray(b"window-geometry")

    store.set_theme(Theme.DARK)
    store.set_recursive_scan(True)
    store.set_window_geometry(geometry)

    assert store.theme() is Theme.DARK
    assert store.recursive_scan()
    assert store.window_geometry() == geometry
    assert set(settings.allKeys()) == {
        "preferences/recursive",
        "preferences/theme",
        "window/geometry",
    }


def test_invalid_saved_theme_falls_back_to_system(tmp_path) -> None:
    settings = QSettings(str(tmp_path / "preferences.ini"), QSettings.Format.IniFormat)
    settings.setValue("preferences/theme", "unknown")

    assert SettingsStore(settings).theme() is Theme.SYSTEM


def test_reset_removes_preferences(tmp_path) -> None:
    settings = QSettings(str(tmp_path / "preferences.ini"), QSettings.Format.IniFormat)
    store = SettingsStore(settings)
    store.set_theme(Theme.LIGHT)
    store.set_recursive_scan(True)

    store.reset()

    assert settings.allKeys() == []
    assert store.theme() is Theme.SYSTEM
    assert store.recursive_scan() is False
