from __future__ import annotations

import sys
from ctypes import wintypes
from typing import Any

from PyQt6.QtCore import QAbstractNativeEventFilter, QObject, Qt, pyqtSlot

WM_MOUSEACTIVATE = 0x0021
MA_ACTIVATE = 1
RESIZE_EDGES = {
    "n": Qt.Edge.TopEdge,
    "s": Qt.Edge.BottomEdge,
    "w": Qt.Edge.LeftEdge,
    "e": Qt.Edge.RightEdge,
}


class MouseActivateFilter(QAbstractNativeEventFilter):
    def nativeEventFilter(self, event_type: object, message: object):
        if sys.platform.startswith("win") and bytes(event_type) == b"windows_generic_MSG":
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_MOUSEACTIVATE:
                    return True, MA_ACTIVATE
            except Exception:
                pass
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
        if handle := self._window.windowHandle():
            handle.startSystemMove()

    @pyqtSlot(str)
    def startResize(self, edges: str) -> None:
        if self._window.is_minimal_ui:
            return
        handle = self._window.windowHandle()
        if handle is None:
            return
        edge_flags = Qt.Edge(0)
        for key, flag in RESIZE_EDGES.items():
            if key in edges:
                edge_flags |= flag
        if edge_flags:
            handle.startSystemResize(edge_flags)

    @pyqtSlot()
    def notifyReady(self) -> None:
        self._window._handle_ui_ready()

    @pyqtSlot(str, str)
    def notifyChange(self, name: str, markdown: str) -> None:
        self._window.note_changed.emit(name, markdown)

    @pyqtSlot()
    def locateDraft(self) -> None:
        self._window.draft_locate_requested.emit()

    @pyqtSlot()
    def confirmSaveDraft(self) -> None:
        self._window.draft_confirm_save_requested.emit()

    @pyqtSlot()
    def discardDraft(self) -> None:
        self._window.draft_discard_requested.emit()
