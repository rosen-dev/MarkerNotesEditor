from __future__ import annotations

import json
import sys
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

from PyQt6.QtCore import QAbstractNativeEventFilter, QEvent, QObject, Qt, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QCloseEvent, QColor, QMoveEvent, QResizeEvent
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

from window_geometry import WindowGeometryStore

WM_MOUSEACTIVATE = 0x0021
MA_ACTIVATE = 1
UI_INDEX = Path(__file__).resolve().parent / "ui" / "index.html"
RESIZE_EDGES = {
    "n": Qt.Edge.TopEdge,
    "s": Qt.Edge.BottomEdge,
    "w": Qt.Edge.LeftEdge,
    "e": Qt.Edge.RightEdge,
}


class _MouseActivateFilter(QAbstractNativeEventFilter):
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
    def __init__(self, window: "MarkerNotesWindow") -> None:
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


class MarkerNotesWindow(QWidget):
    ui_ready = pyqtSignal()
    note_changed = pyqtSignal(str, str)
    window_deactivated = pyqtSignal()
    close_requested = pyqtSignal()
    draft_locate_requested = pyqtSignal()
    draft_confirm_save_requested = pyqtSignal()
    draft_discard_requested = pyqtSignal()

    def __init__(self, settings_path: Path | None = None) -> None:
        super().__init__()
        self._ui_is_ready = False
        self._allow_close = False
        self._in_close_event = False
        self._empty_locked = False
        self._draft_locked = False
        self._requested_readonly = False
        self._pending_js: list[tuple[str, Callable | None]] = []

        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setWindowTitle("Marker Notes Editor")
        self.resize(820, 640)
        self.setMinimumSize(360, 320)
        self._geometry = WindowGeometryStore(self, settings_path=settings_path)
        self._geometry.restore()

        self._native_filter: _MouseActivateFilter | None = None
        if sys.platform.startswith("win"):
            if app := QApplication.instance():
                self._native_filter = _MouseActivateFilter()
                app.installNativeEventFilter(self._native_filter)

        self.web_view = QWebEngineView(self)
        self.web_view.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.web_page = self.web_view.page()
        self.web_page.setBackgroundColor(QColor("#FFFFFF"))

        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)

        self.channel = QWebChannel(self.web_page)
        self.bridge = AppBridge(self)
        self.channel.registerObject("appBridge", self.bridge)
        self.web_page.setWebChannel(self.channel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.web_view)

        self.web_view.load(QUrl.fromLocalFile(str(UI_INDEX)))

    def _exec_js(self, script: str, callback: Callable | None = None) -> None:
        if callback is None:
            self.web_page.runJavaScript(script)
        else:
            self.web_page.runJavaScript(script, callback)

    def _run_js(self, script: str, callback: Callable | None = None) -> None:
        if self._ui_is_ready:
            self._exec_js(script, callback)
        else:
            self._pending_js.append((script, callback))

    def _handle_ui_ready(self) -> None:
        if self._ui_is_ready:
            return
        self._ui_is_ready = True
        pending = self._pending_js
        self._pending_js = []
        for script, callback in pending:
            self._exec_js(script, callback)
        self.ui_ready.emit()

    def _apply_readonly(self) -> None:
        effective = self._empty_locked or self._draft_locked or self._requested_readonly
        flag = "true" if effective else "false"
        self._run_js(f"window.editorAPI && window.editorAPI.setReadonly({flag});")

    def set_note(self, name: str, markdown: str) -> None:
        self._empty_locked = False
        payload = json.dumps({"name": name, "markdown": markdown}, ensure_ascii=False)
        self._run_js(f"window.editorAPI && window.editorAPI.setNote({payload});")
        self._apply_readonly()

    def clear_note(self, hint: str = "") -> None:
        self._empty_locked = True
        encoded = json.dumps(hint, ensure_ascii=False)
        self._run_js(f"window.editorAPI && window.editorAPI.clearNote({encoded});")
        self._apply_readonly()

    def get_note(self, callback: Callable[[str, str], None]) -> None:
        def on_result(val: object) -> None:
            if isinstance(val, dict):
                name = val.get("name")
                markdown = val.get("markdown")
                callback(name if isinstance(name, str) else "", markdown if isinstance(markdown, str) else "")
            else:
                callback("", "")

        self._run_js("window.editorAPI ? window.editorAPI.getNote() : {name: '', markdown: ''}", on_result)

    def set_readonly(self, readonly: bool) -> None:
        self._requested_readonly = bool(readonly)
        self._apply_readonly()

    def show_saving(self, text: str = "") -> None:
        arg = json.dumps(text, ensure_ascii=False) if text else ""
        self._run_js(f"window.editorOverlay && window.editorOverlay.show({arg});")

    def hide_saving(self) -> None:
        self._run_js("window.editorOverlay && window.editorOverlay.hide();")

    def show_draft_banner(
        self,
        step: str,
        target: str = "",
        project: str = "",
        message: str = "",
    ) -> None:
        self._draft_locked = True
        self._apply_readonly()
        payload = json.dumps(
            {
                "step": step,
                "target": target,
                "project": project,
                "message": message,
            },
            ensure_ascii=False,
        )
        self._run_js(f"window.draftBanner && window.draftBanner.show({payload});")

    def hide_draft_banner(self) -> None:
        self._draft_locked = False
        self._run_js("window.draftBanner && window.draftBanner.hide();")
        self._apply_readonly()

    def show_toast(self, message: str, duration_ms: int = 1500) -> None:
        msg = json.dumps(message, ensure_ascii=False)
        self._run_js(f"window.editorAPI && window.editorAPI.showToast({msg}, {int(duration_ms)});")

    def allow_close(self) -> None:
        self._allow_close = True
        if not self._in_close_event:
            self.close()

    def _finalize_close(self, event: QCloseEvent) -> None:
        self._geometry.save_now()
        if self._native_filter is not None:
            if app := QApplication.instance():
                app.removeNativeEventFilter(self._native_filter)
            self._native_filter = None
        event.accept()

    def moveEvent(self, event: QMoveEvent) -> None:
        super().moveEvent(event)
        self._geometry.schedule_save()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._geometry.schedule_save()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                self.web_view.setFocus()
            else:
                self.window_deactivated.emit()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._allow_close or self.receivers(self.close_requested) == 0:
            self._finalize_close(event)
            return
        self._in_close_event = True
        try:
            self.close_requested.emit()
        finally:
            self._in_close_event = False
        if self._allow_close:
            self._finalize_close(event)
            return
        event.ignore()
