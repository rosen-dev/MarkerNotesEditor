from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QPoint
from PyQt6.QtGui import QGuiApplication, QScreen
from PyQt6.QtWidgets import QWidget

from ui.shell.window_chrome import CHROME_HEIGHT, MIN_EDITOR_HEIGHT, MIN_WINDOW_HEIGHT

MAX_SCREEN_HEIGHT_RATIO = 0.6


class WindowAutoHeight:
    def __init__(
        self,
        widget: QWidget,
        is_suspended: Callable[[], bool],
    ) -> None:
        self._widget = widget
        self._is_suspended = is_suspended
        self._editor_height: int | None = None
        self._extra_height = 0
        self._applying = False

    @property
    def is_applying(self) -> bool:
        return self._applying

    def update(self, editor_height: int, extra_height: int = 0) -> None:
        self._editor_height = max(0, int(editor_height))
        self._extra_height = max(0, int(extra_height))
        self.sync()

    def sync(self) -> None:
        if self._editor_height is None or self._is_suspended() or self._widget.isMinimized():
            return
        target_h = self.compute_target_height(self._editor_height, self._extra_height)
        if target_h == self._widget.height():
            return
        self._applying = True
        try:
            self._widget.resize(self._widget.width(), target_h)
        finally:
            self._applying = False

    def max_height(self) -> int:
        screen = self._current_screen()
        if screen is None:
            return MIN_WINDOW_HEIGHT
        avail = screen.availableGeometry()
        ratio_cap = int(avail.height() * MAX_SCREEN_HEIGHT_RATIO)
        avail_bottom = avail.y() + avail.height()
        bottom_cap = avail_bottom - self._widget.y()
        return max(MIN_WINDOW_HEIGHT, min(ratio_cap, bottom_cap))

    def compute_target_height(self, editor_height: int, extra_height: int = 0) -> int:
        desired = max(MIN_EDITOR_HEIGHT, int(editor_height)) + max(0, int(extra_height)) + CHROME_HEIGHT
        return max(MIN_WINDOW_HEIGHT, min(desired, self.max_height()))

    def _current_screen(self) -> QScreen | None:
        geo = self._widget.geometry()
        probe = QPoint(geo.x() + geo.width() // 2, geo.y() + min(geo.height() // 2, 40))
        return (
            QGuiApplication.screenAt(probe)
            or self._widget.screen()
            or QGuiApplication.primaryScreen()
        )
