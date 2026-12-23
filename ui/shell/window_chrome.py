from __future__ import annotations

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QRegion
from PyQt6.QtWidgets import QWidget

TOP_BAR_HEIGHT = 36
BOTTOM_BAR_HEIGHT = 36
CHROME_HEIGHT = TOP_BAR_HEIGHT + BOTTOM_BAR_HEIGHT
MIN_WINDOW_WIDTH = 360
MIN_EDITOR_HEIGHT = 84
MIN_WINDOW_HEIGHT = MIN_EDITOR_HEIGHT + CHROME_HEIGHT
DEFAULT_WINDOW_WIDTH = 820
DEFAULT_WINDOW_HEIGHT = 640
FADE_MASK_DELAY_MS = 220


class WindowChromeMask:
    def __init__(self, widget: QWidget) -> None:
        self._widget = widget
        self._masked = False
        self._timer = QTimer(widget)
        self._timer.setSingleShot(True)
        self._timer.setInterval(FADE_MASK_DELAY_MS)
        self._timer.timeout.connect(self._apply_mask)

    @property
    def is_masked(self) -> bool:
        return self._masked

    def apply_initial_size(self) -> None:
        self._widget.setMinimumSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self._widget.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)

    def set_minimal(self, minimal: bool, immediate: bool = False) -> None:
        if not minimal:
            self._timer.stop()
            if self._masked:
                self._masked = False
                self._widget.clearMask()
            return
        if immediate:
            self._timer.stop()
            self._apply_mask()
        elif not self._masked:
            self._timer.start()

    def update_mask(self) -> None:
        if self._masked:
            self._apply_mask()

    def _apply_mask(self) -> None:
        w = self._widget.width()
        h = max(1, self._widget.height() - CHROME_HEIGHT)
        self._widget.setMask(QRegion(0, TOP_BAR_HEIGHT, w, h))
        self._masked = True
