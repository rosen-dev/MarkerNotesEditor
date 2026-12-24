from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

HWND_TOPMOST = wintypes.HWND(-1)
HWND_NOTOPMOST = wintypes.HWND(-2)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
SKIP_BEHIND_CLASSES = frozenset({"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"})

_win32_ready = False


def _ensure_win32_types() -> None:
    global _win32_ready
    if _win32_ready or not sys.platform.startswith("win"):
        return
    u32 = ctypes.windll.user32
    u32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    u32.SetWindowPos.restype = wintypes.BOOL
    u32.IsWindow.argtypes = [wintypes.HWND]
    u32.IsWindow.restype = wintypes.BOOL
    u32.IsWindowVisible.argtypes = [wintypes.HWND]
    u32.IsWindowVisible.restype = wintypes.BOOL
    u32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u32.GetClassNameW.restype = ctypes.c_int
    if hasattr(u32, "GetWindowLongPtrW"):
        u32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    else:
        u32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u32.GetWindowLongW.restype = wintypes.LONG
    _win32_ready = True


def _get_ex_style(hwnd: int) -> int:
    u32 = ctypes.windll.user32
    if hasattr(u32, "GetWindowLongPtrW"):
        return int(u32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))
    return int(u32.GetWindowLongW(hwnd, GWL_EXSTYLE))


def _window_class(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(128)
    length = ctypes.windll.user32.GetClassNameW(hwnd, buf, len(buf))
    return buf.value[:length] if length > 0 else ""


def is_window_topmost(hwnd: int) -> bool:
    if not sys.platform.startswith("win") or not hwnd:
        return False
    _ensure_win32_types()
    try:
        return bool(_get_ex_style(hwnd) & WS_EX_TOPMOST)
    except Exception:
        return False


def apply_window_topmost(hwnd: int, topmost: bool, behind_hwnd: int = 0) -> None:
    if not sys.platform.startswith("win") or not hwnd:
        return
    _ensure_win32_types()
    u32 = ctypes.windll.user32
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
    try:
        if topmost:
            u32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, flags)
            return
        u32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, flags)
        if (
            behind_hwnd
            and behind_hwnd != hwnd
            and u32.IsWindow(behind_hwnd)
            and u32.IsWindowVisible(behind_hwnd)
            and not (_get_ex_style(behind_hwnd) & WS_EX_TOPMOST)
            and _window_class(behind_hwnd) not in SKIP_BEHIND_CLASSES
        ):
            u32.SetWindowPos(hwnd, behind_hwnd, 0, 0, 0, 0, flags)
    except Exception:
        pass
