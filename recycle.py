"""Przenoszenie plików do Kosza Windows (SHFileOperationW, bez dodatkowych bibliotek)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path

FO_DELETE = 0x0003
FOF_SILENT = 0x0004
FOF_NOCONFIRMATION = 0x0010
FOF_ALLOWUNDO = 0x0040          # do Kosza zamiast trwałego usunięcia
FOF_NOERRORUI = 0x0400


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", ctypes.c_ushort),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


def send_to_recycle_bin(paths: list[Path]) -> list[Path]:
    """Przenosi pliki do Kosza. Zwraca pliki, których nie udało się przenieść."""
    paths = [Path(p).resolve() for p in paths if Path(p).exists()]
    if not paths:
        return []
    buf = ctypes.create_unicode_buffer("\0".join(str(p) for p in paths) + "\0\0")
    op = _SHFILEOPSTRUCTW(
        hwnd=None, wFunc=FO_DELETE, pFrom=ctypes.cast(buf, wintypes.LPCWSTR), pTo=None,
        fFlags=FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI,
    )
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return [p for p in paths if p.exists()]
