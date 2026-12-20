from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QCloseEvent, QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

UI_INDEX = Path(__file__).resolve().parent / "ui" / "index.html"
RESIZE_EDGES = {
    "n": Qt.Edge.TopEdge,
    "s": Qt.Edge.BottomEdge,
    "w": Qt.Edge.LeftEdge,
    "e": Qt.Edge.RightEdge,
}


def build_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 32, 48, 64, 128):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        pad = size * 0.08
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(pad, pad, size - pad * 2, size - pad * 2), size * 0.22, size * 0.22)
        p.fillPath(bg, QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#E0DFDC"), max(1.0, size * 0.045)))
        p.drawPath(bg)

        rx, ry, rw, rh = size * 0.24, size * 0.08, size * 0.22, size * 0.34
        ribbon = QPainterPath()
        ribbon.moveTo(rx, ry)
        ribbon.lineTo(rx + rw, ry)
        ribbon.lineTo(rx + rw, ry + rh)
        ribbon.lineTo(rx + rw * 0.5, ry + rh * 0.72)
        ribbon.lineTo(rx, ry + rh)
        ribbon.closeSubpath()
        p.fillPath(ribbon, QColor("#007FE3"))

        pen = QPen(QColor("#37352F"), max(1.0, size * 0.06), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(size * 0.24, size * 0.56), QPointF(size * 0.76, size * 0.56))
        pen.setColor(QColor("#9B9A97"))
        p.setPen(pen)
        p.drawLine(QPointF(size * 0.24, size * 0.72), QPointF(size * 0.62, size * 0.72))
        p.end()
        icon.addPixmap(pixmap)
    return icon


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

    def __init__(self) -> None:
        super().__init__()
        self._ui_is_ready = False
        self._allow_close = False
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
        if screen := QGuiApplication.primaryScreen():
            geo = screen.availableGeometry()
            self.move(
                max(geo.x(), geo.x() + (geo.width() - self.width()) // 2),
                max(geo.y(), geo.y() + (geo.height() - self.height()) // 2),
            )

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

    def _run_js(self, script: str, callback: Callable | None = None) -> None:
        if self._ui_is_ready:
            if callback is None:
                self.web_page.runJavaScript(script)
            else:
                self.web_page.runJavaScript(script, callback)
        else:
            self._pending_js.append((script, callback))

    def _handle_ui_ready(self) -> None:
        if self._ui_is_ready:
            return
        self._ui_is_ready = True
        pending = self._pending_js
        self._pending_js = []
        for script, callback in pending:
            if callback is None:
                self.web_page.runJavaScript(script)
            else:
                self.web_page.runJavaScript(script, callback)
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
        self.close()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.window_deactivated.emit()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._allow_close or self.receivers(self.close_requested) == 0:
            event.accept()
            return
        event.ignore()
        self.close_requested.emit()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Marker Notes Editor")
    app.setStyle("Fusion")
    app.setWindowIcon(build_app_icon())

    if not UI_INDEX.exists():
        raise FileNotFoundError(f"UI entry file not found: {UI_INDEX}")

    window = MarkerNotesWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
