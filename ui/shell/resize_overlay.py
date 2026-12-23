from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QRect, QTimer, Qt
from PyQt6.QtGui import QColor, QPaintEvent, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QWidget

from ui.shell.window_chrome import BOTTOM_BAR_HEIGHT

FOOTER_BG_COLOR = QColor("#7e7e7e")
RESIZE_BACKDROP_COLOR = QColor("#8c8c8c")
RESIZE_BORDER_COLOR = QColor("#6a6a6a")
RIGHT_CAP_WIDTH = 2
SIZE_MOVE_GUARD_MS = 180
RESIZE_FINISH_DELAY_MS = 45


class ResizeFooterOverlay(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._owner = parent
        self._pixmap: QPixmap | None = None
        self._snap_w = 0
        self.hide()

    def _target_rect(self) -> QRect:
        g = self._owner.geometry()
        return QRect(g.x(), g.y() + g.height() - BOTTOM_BAR_HEIGHT, g.width(), BOTTOM_BAR_HEIGHT)

    def begin(self, source: QWidget) -> None:
        w = source.width()
        h = source.height()
        if w <= 0 or h < BOTTOM_BAR_HEIGHT:
            return
        self._pixmap = source.grab(QRect(0, h - BOTTOM_BAR_HEIGHT, w, BOTTOM_BAR_HEIGHT))
        self._snap_w = w
        self.setGeometry(self._target_rect())
        self.show()
        self.raise_()
        self.repaint()

    def sync_geometry(self, width: int, height: int) -> None:
        if self.isVisible() and width > 0 and height >= BOTTOM_BAR_HEIGHT:
            self.setGeometry(self._target_rect())
            self.repaint()

    def finish(self) -> None:
        self.hide()
        self._pixmap = None
        self._snap_w = 0

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        r = self.rect()
        if self._pixmap is None or self._pixmap.isNull() or self._snap_w <= RIGHT_CAP_WIDTH * 2:
            p.fillRect(r, FOOTER_BG_COLOR)
            p.end()
            return
        w = r.width()
        h = r.height()
        if w == self._snap_w:
            p.drawPixmap(0, 0, self._pixmap)
            p.end()
            return
        dpr = self._pixmap.devicePixelRatioF()
        pw = self._pixmap.width()
        ph = self._pixmap.height()
        cap_px = max(1, round(RIGHT_CAP_WIDTH * dpr))
        left_w = max(0, min(w - RIGHT_CAP_WIDTH, self._snap_w - RIGHT_CAP_WIDTH))
        left_px = max(0, min(pw - cap_px, round(left_w * dpr)))
        if left_w > 0 and left_px > 0:
            p.drawPixmap(QRect(0, 0, left_w, h), self._pixmap, QRect(0, 0, left_px, ph))
        mid_w = w - RIGHT_CAP_WIDTH - left_w
        if mid_w > 0:
            slice_w = max(1, round(dpr))
            slice_x = max(0, pw - cap_px - max(slice_w * 2, 2))
            p.drawPixmap(QRect(left_w, 0, mid_w, h), self._pixmap, QRect(slice_x, 0, slice_w, ph))
        p.drawPixmap(
            QRect(w - RIGHT_CAP_WIDTH, 0, RIGHT_CAP_WIDTH, h),
            self._pixmap,
            QRect(pw - cap_px, 0, cap_px, ph),
        )
        p.end()


class WindowResizeController:
    def __init__(
        self,
        window: QWidget,
        source: QWidget,
        set_resizing_class: Callable[[bool], None],
        on_state_change: Callable[[], None],
    ) -> None:
        self._window = window
        self._source = source
        self._set_resizing_class = set_resizing_class
        self._on_state_change = on_state_change
        self._in_size_move = False
        self._resizing = False
        self._modal_entered = False

        self.footer = ResizeFooterOverlay(window)

        self._guard_timer = QTimer(window)
        self._guard_timer.setInterval(SIZE_MOVE_GUARD_MS)
        self._guard_timer.timeout.connect(self._on_guard_timeout)

        self._finish_timer = QTimer(window)
        self._finish_timer.setSingleShot(True)
        self._finish_timer.setInterval(RESIZE_FINISH_DELAY_MS)
        self._finish_timer.timeout.connect(self._finish_overlay)

    @property
    def is_active(self) -> bool:
        return self._in_size_move or self._resizing

    @property
    def is_resizing(self) -> bool:
        return self._resizing

    def start_drag(self) -> None:
        handle = self._window.windowHandle()
        if handle is None:
            return
        self._in_size_move = True
        self._modal_entered = False
        self._guard_timer.start()
        self._on_state_change()
        handle.startSystemMove()

    def start_resize(self, edge_flags: Qt.Edge) -> None:
        handle = self._window.windowHandle()
        if handle is None:
            return
        self._finish_timer.stop()
        if not self._resizing:
            self._resizing = True
            self.footer.begin(self._source)
            self._set_resizing_class(True)
            self._window.update()
        self._in_size_move = True
        self._modal_entered = False
        self._guard_timer.start()
        self._on_state_change()
        handle.startSystemResize(edge_flags)

    def on_enter_size_move(self) -> None:
        self._in_size_move = True
        self._modal_entered = True
        self._guard_timer.stop()
        self._on_state_change()

    def on_exit_size_move(self) -> None:
        self._in_size_move = False
        self._modal_entered = False
        self._guard_timer.stop()
        if self._resizing:
            self._set_resizing_class(False)
            self._finish_timer.start()
        else:
            self._on_state_change()

    def sync_geometry(self, width: int, height: int) -> None:
        self.footer.sync_geometry(width, height)

    def paint_backdrop(self) -> None:
        if not self._resizing:
            return
        p = QPainter(self._window)
        r = self._window.rect()
        p.fillRect(r, RESIZE_BACKDROP_COLOR)
        p.setPen(RESIZE_BORDER_COLOR)
        p.drawRect(r.adjusted(0, 0, -1, -1))
        p.end()

    def abort(self) -> None:
        self._guard_timer.stop()
        self._finish_timer.stop()
        self._in_size_move = False
        self._modal_entered = False
        if self._resizing:
            self._resizing = False
            self.footer.finish()
            self._set_resizing_class(False)

    def _on_guard_timeout(self) -> None:
        if not self._modal_entered and not QApplication.mouseButtons():
            self.on_exit_size_move()

    def _finish_overlay(self) -> None:
        self._resizing = False
        self.footer.finish()
        self._window.update()
        self._on_state_change()
