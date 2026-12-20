from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PM_TITLES = ("Project Manager", "项目管理器")


def _process_basename(pid: int) -> str:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(512)
        buf = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name.lower()
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _list_resolve_window_titles() -> list[str]:
    user32 = ctypes.windll.user32
    titles: list[str] = []
    pid_cache: dict[int, bool] = {}

    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        pid_val = pid.value
        if pid_val not in pid_cache:
            pid_cache[pid_val] = _process_basename(pid_val) == "resolve.exe"
        if not pid_cache[pid_val]:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            titles.append("")
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        titles.append(buf.value.strip())
        return True

    user32.EnumWindows(enum_proc_type(callback), 0)
    return titles


def classify_resolve_titles(titles: list[str]) -> str:
    if not titles:
        return "not_running"
    for title in titles:
        if title in PM_TITLES:
            return "project_manager"
        for suffix in PM_TITLES:
            if title.endswith(f"- {suffix}") or title.endswith(f"— {suffix}"):
                return "project_manager"
    for title in titles:
        if title.startswith("DaVinci Resolve") and " - " in title:
            return "ready"
    return "starting"


def check_resolve_window_state() -> str:
    if not sys.platform.startswith("win"):
        return "ready"
    try:
        titles = _list_resolve_window_titles()
    except Exception:
        return "ready"
    return classify_resolve_titles(titles)
