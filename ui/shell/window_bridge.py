from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes
from typing import Any

from PyQt6.QtCore import QAbstractNativeEventFilter, QObject, Qt, pyqtSlot

WM_MOUSEACTIVATE = 0x0021
WM_MOUSEMOVE = 0x0200
WM_ENTERSIZEMOVE = 0x0231
WM_EXITSIZEMOVE = 0x0232
MA_ACTIVATE = 1
RESIZE_EDGES = {
    "w": Qt.Edge.LeftEdge,
    "e": Qt.Edge.RightEdge,
}


class MouseActivateFilter(QAbstractNativeEventFilter):
    def __init__(
        self,
        get_hwnd: Callable[[], int] | None = None,
        is_hovered: Callable[[], bool] | None = None,
        on_mouse_move: Callable[[], None] | None = None,
        on_enter_size_move: Callable[[], None] | None = None,
        on_exit_size_move: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self._get_hwnd = get_hwnd
        self._is_hovered = is_hovered
        self._on_mouse_move = on_mouse_move
        self._on_enter_size_move = on_enter_size_move
        self._on_exit_size_move = on_exit_size_move
        self._user32 = ctypes.windll.user32 if sys.platform.startswith("win") else None
        if self._user32 is not None:
            self._user32.IsChild.argtypes = [wintypes.HWND, wintypes.HWND]
            self._user32.IsChild.restype = wintypes.BOOL

    def _belongs_to_window(self, msg_hwnd: int) -> bool:
        if self._get_hwnd is None or not msg_hwnd:
            return False
        win_hwnd = self._get_hwnd()
        if not win_hwnd:
            return False
        if msg_hwnd == win_hwnd:
            return True
        return bool(self._user32 and self._user32.IsChild(win_hwnd, msg_hwnd))

    def nativeEventFilter(self, event_type: object, message: object):
        if not (sys.platform.startswith("win") and bytes(event_type) == b"windows_generic_MSG"):
            return False, 0
        try:
            msg = wintypes.MSG.from_address(int(message))
        except (TypeError, ValueError, OSError):
            return False, 0
        if msg.message == WM_MOUSEACTIVATE:
            return True, MA_ACTIVATE
        if msg.message == WM_MOUSEMOVE:
            if (
                self._on_mouse_move is not None
                and (self._is_hovered is None or not self._is_hovered())
                and self._belongs_to_window(msg.hWnd)
            ):
                self._on_mouse_move()
        elif msg.message == WM_ENTERSIZEMOVE:
            if (
                self._on_enter_size_move is not None
                and self._get_hwnd is not None
                and msg.hWnd == self._get_hwnd()
            ):
                self._on_enter_size_move()
        elif msg.message == WM_EXITSIZEMOVE:
            if (
                self._on_exit_size_move is not None
                and self._get_hwnd is not None
                and msg.hWnd == self._get_hwnd()
            ):
                self._on_exit_size_move()
        return False, 0


class AppBridge(QObject):
    def __init__(self, window: Any) -> None:
        super().__init__(window)
        self._window = window

    @pyqtSlot()
    def minimizeWindow(self) -> None:
        self._window.showMinimized()

    @pyqtSlot()
    def closeWindow(self) -> None:
        self._window.close()

    @pyqtSlot()
    def startDrag(self) -> None:
        self._window._start_system_drag()

    @pyqtSlot(str)
    def startResize(self, edges: str) -> None:
        if self._window.is_minimal_ui:
            return
        edge_flags = Qt.Edge(0)
        for key, flag in RESIZE_EDGES.items():
            if key in edges:
                edge_flags |= flag
        if edge_flags:
            self._window._start_system_resize(edge_flags)

    @pyqtSlot(bool)
    def setChromePinned(self, pinned: bool) -> None:
        self._window._set_chrome_pinned(pinned)

    @pyqtSlot(int, int)
    def setContentHeight(self, editor_height: int, extra_height: int) -> None:
        self._window._set_content_height(editor_height, extra_height)

    @pyqtSlot()
    def notifyReady(self) -> None:
        self._window._handle_ui_ready()

    @pyqtSlot(str, str)
    def notifyChange(self, name: str, markdown: str) -> None:
        self._window.note_changed.emit(name, markdown)

    @pyqtSlot(bool)
    def notifyComposition(self, composing: bool) -> None:
        self._window.composition_changed.emit(bool(composing))

    @pyqtSlot()
    def requestExitEdit(self) -> None:
        self._window.edit_exit_requested.emit()

    @pyqtSlot()
    def locateDraft(self) -> None:
        self._window.draft_locate_requested.emit()

    @pyqtSlot()
    def confirmSaveDraft(self) -> None:
        self._window.draft_confirm_save_requested.emit()

    @pyqtSlot()
    def discardDraft(self) -> None:
        self._window.draft_discard_requested.emit()
