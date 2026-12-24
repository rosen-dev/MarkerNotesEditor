from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes

from PyQt6.QtCore import QAbstractNativeEventFilter, QObject, QTimer
from PyQt6.QtWidgets import QApplication

from backend.resolve_guard import find_ready_resolve_hwnd, is_ready_resolve_hwnd

HOTKEY_ID = 0x4D4E
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_NUMPAD0 = 0x60
WM_HOTKEY = 0x0312
EVENT_SYSTEM_FOREGROUND = 0x0003
WINEVENT_OUTOFCONTEXT = 0x0000

WINEVENTPROC = (
    ctypes.WINFUNCTYPE(
        None,
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.HWND,
        wintypes.LONG,
        wintypes.LONG,
        wintypes.DWORD,
        wintypes.DWORD,
    )
    if sys.platform.startswith("win")
    else None
)

_win32_ready = False


def _ensure_win32_types() -> None:
    global _win32_ready
    if _win32_ready or not sys.platform.startswith("win"):
        return
    u32 = ctypes.windll.user32
    u32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    u32.RegisterHotKey.restype = wintypes.BOOL
    u32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    u32.UnregisterHotKey.restype = wintypes.BOOL
    u32.GetForegroundWindow.argtypes = []
    u32.GetForegroundWindow.restype = wintypes.HWND
    if WINEVENTPROC is not None:
        u32.SetWinEventHook.argtypes = [
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HMODULE,
            WINEVENTPROC,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
        ]
        u32.SetWinEventHook.restype = wintypes.HANDLE
    u32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
    u32.UnhookWinEvent.restype = wintypes.BOOL
    _win32_ready = True


class _HotKeyEventFilter(QAbstractNativeEventFilter):
    def __init__(self, on_hotkey: Callable[[], None]) -> None:
        super().__init__()
        self._on_hotkey = on_hotkey

    def nativeEventFilter(self, event_type: object, message: object):
        if not (sys.platform.startswith("win") and bytes(event_type) == b"windows_generic_MSG"):
            return False, 0
        try:
            msg = wintypes.MSG.from_address(int(message))
        except (TypeError, ValueError, OSError):
            return False, 0
        if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
            self._on_hotkey()
            return True, 0
        return False, 0


class ResolveHotkeyController(QObject):
    def __init__(
        self,
        parent: QObject,
        can_register: Callable[[], bool],
        is_editor_active: Callable[[], bool],
        on_triggered: Callable[[], None],
        on_foreground_change: Callable[[int, bool, bool], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._can_register = can_register
        self._is_editor_active = is_editor_active
        self._on_triggered = on_triggered
        self._on_foreground_change = on_foreground_change
        self._registered = False
        self._started = False
        self._stopped = False
        self._last_resolve_hwnd = 0
        self._hook_handle = 0
        self._win_event_proc = None
        self._event_filter: _HotKeyEventFilter | None = None

    @property
    def is_registered(self) -> bool:
        return self._registered

    def start(self) -> None:
        if self._started or self._stopped or not sys.platform.startswith("win"):
            return
        _ensure_win32_types()
        app = QApplication.instance()
        if app is None:
            return
        self._started = True
        self._event_filter = _HotKeyEventFilter(self._on_hotkey)
        app.installNativeEventFilter(self._event_filter)
        if WINEVENTPROC is not None:
            self._win_event_proc = WINEVENTPROC(self._on_win_event)
            hook = ctypes.windll.user32.SetWinEventHook(
                EVENT_SYSTEM_FOREGROUND,
                EVENT_SYSTEM_FOREGROUND,
                None,
                self._win_event_proc,
                0,
                0,
                WINEVENT_OUTOFCONTEXT,
            )
            self._hook_handle = int(hook or 0)
        self.sync()

    def stop(self) -> None:
        self._stopped = True
        self._unregister()
        if sys.platform.startswith("win") and self._hook_handle:
            _ensure_win32_types()
            ctypes.windll.user32.UnhookWinEvent(self._hook_handle)
            self._hook_handle = 0
        self._win_event_proc = None
        if self._event_filter is not None:
            if app := QApplication.instance():
                app.removeNativeEventFilter(self._event_filter)
            self._event_filter = None

    def sync(self) -> None:
        if self._stopped or not self._started or not sys.platform.startswith("win"):
            return
        fg = int(ctypes.windll.user32.GetForegroundWindow() or 0)
        fg_is_resolve = bool(fg and is_ready_resolve_hwnd(fg))
        if fg_is_resolve:
            self._last_resolve_hwnd = fg
        editor_active = self._is_editor_active()
        should_register = (fg_is_resolve or editor_active) and self._can_register()
        if should_register and not self._registered:
            self._register()
        elif not should_register and self._registered:
            self._unregister()
        if self._on_foreground_change is not None:
            self._on_foreground_change(fg, fg_is_resolve, editor_active)

    def target_resolve_hwnd(self) -> int:
        if self._last_resolve_hwnd and is_ready_resolve_hwnd(self._last_resolve_hwnd):
            return self._last_resolve_hwnd
        found = find_ready_resolve_hwnd()
        if found:
            self._last_resolve_hwnd = found
        return found

    def _register(self) -> None:
        if self._registered:
            return
        ok = ctypes.windll.user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_NOREPEAT, VK_NUMPAD0)
        self._registered = bool(ok)

    def _unregister(self) -> None:
        if not self._registered:
            return
        if sys.platform.startswith("win"):
            _ensure_win32_types()
            ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
        self._registered = False

    def _on_win_event(
        self,
        _hook: int,
        _event: int,
        hwnd: int,
        _id_object: int,
        _id_child: int,
        _event_thread: int,
        _event_time: int,
    ) -> None:
        if self._stopped:
            return
        QTimer.singleShot(0, self.sync)

    def _on_hotkey(self) -> None:
        if self._stopped:
            return
        fg = int(ctypes.windll.user32.GetForegroundWindow() or 0)
        fg_is_resolve = bool(fg and is_ready_resolve_hwnd(fg))
        if fg_is_resolve:
            self._last_resolve_hwnd = fg
        if not self._can_register() or not (fg_is_resolve or self._is_editor_active()):
            self.sync()
            return
        self._on_triggered()
        self.sync()
