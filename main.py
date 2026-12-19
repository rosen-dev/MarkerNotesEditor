from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QUrl, pyqtSlot
from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap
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

    @pyqtSlot(str, result=bool)
    def copyText(self, text: str) -> bool:
        cb = QGuiApplication.clipboard()
        if cb is None:
            return False
        cb.setText(text)
        return True


class MarkerNotesWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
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
