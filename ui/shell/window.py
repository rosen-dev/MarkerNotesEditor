from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QEvent, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QColor, QMoveEvent, QResizeEvent, QSurfaceFormat
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

from ui.shell.window_bridge import AppBridge, MouseActivateFilter
from ui.shell.window_chrome import CHROME_HEIGHT, TOP_BAR_HEIGHT, WindowChromeMask
from ui.shell.window_geometry import WindowGeometryStore

UI_INDEX = Path(__file__).resolve().parent.parent / "index.html"


def configure_surface_format() -> None:
    fmt = QSurfaceFormat.defaultFormat()
    fmt.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(fmt)


class MarkerNotesWindow(QWidget):
    ui_ready = pyqtSignal()
    note_changed = pyqtSignal(str, str)
    window_deactivated = pyqtSignal()
    close_requested = pyqtSignal()
    window_closed = pyqtSignal()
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
        self._minimal_ui: bool | None = None
        self._pending_js: list[tuple[str, Callable | None]] = []

        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("Marker Notes Editor")
        self._chrome = WindowChromeMask(self)
        self._chrome.apply_initial_size()
        self._geometry = WindowGeometryStore(self, settings_path=settings_path)
        self._geometry.restore(chrome_top=TOP_BAR_HEIGHT, chrome_height=CHROME_HEIGHT)

        self._native_filter: MouseActivateFilter | None = None
        if sys.platform.startswith("win"):
            if app := QApplication.instance():
                self._native_filter = MouseActivateFilter()
                app.installNativeEventFilter(self._native_filter)

        self.web_view = QWebEngineView(self)
        self.web_view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.web_view.setStyleSheet("background: transparent;")
        self.web_page = self.web_view.page()
        self.web_page.setBackgroundColor(QColor(0, 0, 0, 0))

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
        self._sync_minimal_ui(immediate=not self.isVisible())
        self.ui_ready.emit()

    @property
    def is_minimal_ui(self) -> bool:
        return bool(self._minimal_ui)

    def _apply_minimal_ui(self, minimal: bool, immediate: bool = False) -> None:
        self._chrome.set_minimal(minimal, immediate=immediate)
        if self._minimal_ui is minimal:
            return
        self._minimal_ui = minimal
        flag = "true" if minimal else "false"
        self._run_js(f"document.body && document.body.classList.toggle('ui-minimal', {flag});")

    def _sync_minimal_ui(self, immediate: bool = False) -> None:
        self._apply_minimal_ui(not self.isActiveWindow() and not self._draft_locked, immediate=immediate)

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
        self._sync_minimal_ui()
        payload = json.dumps(
            {"step": step, "target": target, "project": project, "message": message},
            ensure_ascii=False,
        )
        self._run_js(f"window.draftBanner && window.draftBanner.show({payload});")

    def hide_draft_banner(self) -> None:
        self._draft_locked = False
        self._run_js("window.draftBanner && window.draftBanner.hide();")
        self._apply_readonly()
        self._sync_minimal_ui()

    def show_toast(self, message: str, duration_ms: int = 1500) -> None:
        msg = json.dumps(message, ensure_ascii=False)
        self._run_js(f"window.editorAPI && window.editorAPI.showToast({msg}, {int(duration_ms)});")

    def show_passive(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self._sync_minimal_ui()
            return
        if self.isMinimized():
            self.hide()
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self._sync_minimal_ui(immediate=True)
        self.show()

    def show_active(self) -> None:
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self._apply_minimal_ui(False, immediate=True)
        self.show()
        self.raise_()
        self.activateWindow()

    def hide_window(self) -> None:
        if self.isVisible():
            self.hide()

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
        self.window_closed.emit()

    def moveEvent(self, event: QMoveEvent) -> None:
        super().moveEvent(event)
        self._geometry.schedule_save()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._chrome.update_mask()
        self._geometry.schedule_save()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange:
            self._sync_minimal_ui()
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
