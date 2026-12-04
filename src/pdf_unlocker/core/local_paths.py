"""Reject explicit network and device paths before accessing the filesystem."""

import os
import sys
from pathlib import PureWindowsPath


def _windows_drive_is_local(root: str) -> bool:
    import ctypes

    get_drive_type = ctypes.WinDLL("kernel32").GetDriveTypeW
    get_drive_type.argtypes = [ctypes.c_wchar_p]
    get_drive_type.restype = ctypes.c_uint
    return get_drive_type(root) in (2, 3, 5, 6)


def is_supported_local_path(path: str | os.PathLike[str]) -> bool:
    text = os.fspath(path)
    if text.replace(chr(92), "/").startswith("//"):
        return False
    if sys.platform != "win32":
        return True
    windows_path = PureWindowsPath(text)
    if windows_path.drive and not windows_path.root:
        return False
    absolute = PureWindowsPath(os.path.abspath(text))
    if any(
        ":" in part or PureWindowsPath(part).is_reserved()
        for part in absolute.parts[1:]
    ):
        return False
    return bool(absolute.drive) and _windows_drive_is_local(absolute.anchor)
