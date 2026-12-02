"""Shared pytest fixtures."""

from pathlib import Path

import pytest


@pytest.fixture
def temporary_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Change to an isolated temporary directory for filesystem tests."""
    monkeypatch.chdir(tmp_path)
    return tmp_path
