"""Reject explicit network namespaces before filesystem access."""

from pathlib import Path

import pytest

from pdf_unlocker.core import local_paths
from pdf_unlocker.core.discovery import discover_pdfs
from pdf_unlocker.models import FileStatus


@pytest.mark.parametrize(
    "path",
    [
        "//server/share/a.pdf",
        r"\\server\share\a.pdf",
        r"\\?\UNC\server\share\a.pdf",
        r"\\.\device",
    ],
)
def test_explicit_network_and_device_paths_are_rejected(path):
    assert not local_paths.is_supported_local_path(path)


def test_discovery_rejects_unc_before_stat(monkeypatch):
    def unexpected_stat(*_args, **_kwargs):
        pytest.fail("Network input was probed.")

    monkeypatch.setattr(Path, "stat", unexpected_stat)
    outcome = discover_pdfs([Path("//server/share/a.pdf")])
    assert outcome.files == ()
    assert outcome.errors[0].status == FileStatus.IO_ERROR
