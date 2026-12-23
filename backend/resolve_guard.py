from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SW_RESTORE = 9
PM_TITLES = ("Project Manager", "项目管理器")
FULL_SCAN_INTERVAL_SEC = 0.5

WNDENUMPROC = (
    ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    if sys.platform.startswith("win")
    else None
)

_win32_ready = False
_cached_ready_hwnd = 0
_last_full_scan = 0.0


def _ensure_win32_types() -> None:
    global _win32_ready
    if _win32_ready or not sys.platform.startswith("win"):
        return
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL

    u32 = ctypes.windll.user32
    u32.IsWindow.argtypes = [wintypes.HWND]
    u32.IsWindow.restype = wintypes.BOOL
    u32.IsWindowVisible.argtypes = [wintypes.HWND]
    u32.IsWindowVisible.restype = wintypes.BOOL
    u32.IsIconic.argtypes = [wintypes.HWND]
    u32.IsIconic.restype = wintypes.BOOL
    u32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    u32.ShowWindow.restype = wintypes.BOOL
    u32.SetForegroundWindow.argtypes = [wintypes.HWND]
    u32.SetForegroundWindow.restype = wintypes.BOOL
    u32.GetForegroundWindow.argtypes = []
    u32.GetForegroundWindow.restype = wintypes.HWND
    u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u32.GetWindowThreadProcessId.restype = wintypes.DWORD
    u32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    u32.GetWindowTextLengthW.restype = ctypes.c_int
    u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u32.GetWindowTextW.restype = ctypes.c_int
    u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    u32.FindWindowW.restype = wintypes.HWND
    if WNDENUMPROC is not None:
        u32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
        u32.EnumWindows.restype = wintypes.BOOL
    _win32_ready = True


def _process_basename(pid: int) -> str:
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(512)
        buf = ctypes.create_unicode_buffer(size.value)
        if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name.lower()
        return ""
    finally:
        k32.CloseHandle(handle)


def _window_title(hwnd: int) -> str:
    u32 = ctypes.windll.user32
    length = u32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    u32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value.strip()


def _is_pm_title(title: str) -> bool:
    if title in PM_TITLES:
        return True
    return any(title.endswith(f"- {suffix}") or title.endswith(f"— {suffix}") for suffix in PM_TITLES)


def _is_ready_title(title: str) -> bool:
    return title.startswith("DaVinci Resolve") and " - " in title and not _is_pm_title(title)


def _pm_window_visible() -> bool:
    u32 = ctypes.windll.user32
    for title in PM_TITLES:
        hwnd = u32.FindWindowW(None, title)
        if hwnd and u32.IsWindowVisible(hwnd):
            return True
    return False


def _list_resolve_windows() -> list[tuple[int, str]]:
    u32 = ctypes.windll.user32
    found: list[tuple[int, str]] = []
    pid_cache: dict[int, bool] = {}

    def callback(hwnd: int, _lparam: int) -> bool:
        if not u32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        pid_val = pid.value
        if pid_val not in pid_cache:
            pid_cache[pid_val] = _process_basename(pid_val) == "resolve.exe"
        if not pid_cache[pid_val]:
            return True
        found.append((int(hwnd), _window_title(hwnd)))
        return True

    assert WNDENUMPROC is not None
    u32.EnumWindows(WNDENUMPROC(callback), 0)
    return found


def classify_resolve_titles(titles: list[str]) -> str:
    if not titles:
        return "not_running"
    for title in titles:
        if _is_pm_title(title):
            return "project_manager"
    for title in titles:
        if _is_ready_title(title):
            return "ready"
    return "starting"


def check_resolve_window_state() -> str:
    global _cached_ready_hwnd, _last_full_scan
    if not sys.platform.startswith("win"):
        return "ready"
    _ensure_win32_types()
    now = time.monotonic()
    try:
        if _cached_ready_hwnd and (now - _last_full_scan) < FULL_SCAN_INTERVAL_SEC:
            u32 = ctypes.windll.user32
            if (
                u32.IsWindow(_cached_ready_hwnd)
                and u32.IsWindowVisible(_cached_ready_hwnd)
                and _is_ready_title(_window_title(_cached_ready_hwnd))
                and not _pm_window_visible()
            ):
                return "ready"
            _cached_ready_hwnd = 0

        windows = _list_resolve_windows()
        _last_full_scan = now
        state = classify_resolve_titles([title for _hwnd, title in windows])
        if state == "ready":
            _cached_ready_hwnd = next((hwnd for hwnd, title in windows if _is_ready_title(title)), 0)
        else:
            _cached_ready_hwnd = 0
        return state
    except Exception:
        _cached_ready_hwnd = 0
        return "ready"


def is_ready_resolve_hwnd(hwnd: int) -> bool:
    if not sys.platform.startswith("win") or not hwnd:
        return False
    _ensure_win32_types()
    u32 = ctypes.windll.user32
    try:
        if not u32.IsWindow(hwnd) or not u32.IsWindowVisible(hwnd):
            return False
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value or _process_basename(pid.value) != "resolve.exe":
            return False
        if not _is_ready_title(_window_title(hwnd)):
            return False
        return not _pm_window_visible()
    except Exception:
        return False


def find_ready_resolve_hwnd() -> int:
    global _cached_ready_hwnd, _last_full_scan
    if not sys.platform.startswith("win"):
        return 0
    _ensure_win32_types()
    u32 = ctypes.windll.user32
    try:
        if (
            _cached_ready_hwnd
            and u32.IsWindow(_cached_ready_hwnd)
            and u32.IsWindowVisible(_cached_ready_hwnd)
            and _is_ready_title(_window_title(_cached_ready_hwnd))
            and not _pm_window_visible()
        ):
            return _cached_ready_hwnd
        windows = _list_resolve_windows()
        _last_full_scan = time.monotonic()
        state = classify_resolve_titles([title for _hwnd, title in windows])
        if state == "ready":
            _cached_ready_hwnd = next((hwnd for hwnd, title in windows if _is_ready_title(title)), 0)
            return _cached_ready_hwnd
        _cached_ready_hwnd = 0
        return 0
    except Exception:
        return 0


def focus_window_hwnd(hwnd: int) -> bool:
    if not sys.platform.startswith("win") or not hwnd:
        return False
    _ensure_win32_types()
    u32 = ctypes.windll.user32
    try:
        if not u32.IsWindow(hwnd) or not u32.IsWindowVisible(hwnd):
            return False
        if u32.IsIconic(hwnd):
            u32.ShowWindow(hwnd, SW_RESTORE)
        return bool(u32.SetForegroundWindow(hwnd))
    except Exception:
        return False
