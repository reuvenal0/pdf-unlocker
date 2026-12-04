"""Create and pin a Windows staging directory with a protected owner-only ACL."""

import ctypes
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path


class _SecurityAttributes(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.DWORD),
        ("descriptor", wintypes.LPVOID),
        ("inherit_handle", wintypes.BOOL),
    ]


@contextmanager
def _pin_directory(path: Path) -> Iterator[None]:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel.CreateFileW
    create_file.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    create_file.restype = wintypes.HANDLE
    # Share reads and writes, but prevent deletion or renaming while in use.
    handle = create_file(str(path), 0x80, 3, None, 3, 0x02000000, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    close_handle = kernel.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    try:
        yield
    finally:
        close_handle(handle)


@contextmanager
def create_private_directory(parent: Path, path: Path) -> Iterator[None]:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    convert = security.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convert.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.LPVOID),
        wintypes.LPVOID,
    ]
    convert.restype = wintypes.BOOL
    descriptor = wintypes.LPVOID()
    # Protected DACL. Owner Rights is inherited by files created inside.
    if not convert("D:P(A;OICI;FA;;;OW)", 1, ctypes.byref(descriptor), None):
        raise ctypes.WinError(ctypes.get_last_error())
    create_directory = kernel.CreateDirectoryW
    create_directory.argtypes = [
        wintypes.LPCWSTR,
        ctypes.POINTER(_SecurityAttributes),
    ]
    create_directory.restype = wintypes.BOOL
    free = kernel.LocalFree
    free.argtypes = [wintypes.HLOCAL]
    free.restype = wintypes.HLOCAL
    try:
        with _pin_directory(parent):
            attributes = _SecurityAttributes(
                ctypes.sizeof(_SecurityAttributes), descriptor, False
            )
            if not create_directory(str(path), ctypes.byref(attributes)):
                raise ctypes.WinError(ctypes.get_last_error())
            identity = path.lstat()
            try:
                with _pin_directory(path):
                    if (
                        not os.path.samestat(identity, path.lstat())
                        or path.is_junction()
                        or path.is_symlink()
                    ):
                        raise OSError("The staging directory changed before opening.")
                    try:
                        yield
                    finally:
                        (path / "output.tmp").unlink(missing_ok=True)
            finally:
                current = path.lstat()
                if not stat.S_ISDIR(current.st_mode) or not os.path.samestat(
                    identity, current
                ):
                    raise OSError("The staging directory changed before cleanup.")
                path.rmdir()
    finally:
        free(descriptor)
