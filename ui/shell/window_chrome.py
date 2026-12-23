from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QRect, QTimer
from PyQt6.QtGui import QCursor, QRegion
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
HOVER_WATCH_MS = 60
HOVER_LEAVE_DELAY_MS = 60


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


class WindowHoverTracker:
    def __init__(
        self,
        widget: QWidget,
        is_masked: Callable[[], bool],
        is_locked: Callable[[], bool],
        on_change: Callable[[bool], None],
    ) -> None:
        self._widget = widget
        self._is_masked = is_masked
        self._is_locked = is_locked
        self._on_change = on_change
        self._hovered = False

        self._watch_timer = QTimer(widget)
        self._watch_timer.setInterval(HOVER_WATCH_MS)
        self._watch_timer.timeout.connect(self._on_watch_tick)

        self._leave_timer = QTimer(widget)
        self._leave_timer.setSingleShot(True)
        self._leave_timer.setInterval(HOVER_LEAVE_DELAY_MS)
        self._leave_timer.timeout.connect(self._commit_leave)

    @property
    def is_hovered(self) -> bool:
        return self._hovered

    def cursor_in_visible_area(self) -> bool:
        if not self._widget.isVisible() or self._widget.isMinimized():
            return False
        local = self._widget.mapFromGlobal(QCursor.pos())
        w = self._widget.width()
        h = self._widget.height()
        if self._is_masked():
            rect = QRect(0, TOP_BAR_HEIGHT, w, max(0, h - CHROME_HEIGHT))
        else:
            rect = QRect(0, 0, w, h)
        return rect.contains(local)

    def on_enter(self) -> None:
        if not self._widget.isVisible() or self._widget.isMinimized():
            return
        self._leave_timer.stop()
        if not self._hovered:
            self._hovered = True
            self._watch_timer.start()
            self._on_change(True)

    def on_leave(self) -> None:
        if not self._hovered or self._is_locked():
            return
        if not self._leave_timer.isActive():
            self._leave_timer.start()

    def recheck(self) -> None:
        if self._hovered and not self._is_locked() and not self.cursor_in_visible_area():
            self.on_leave()

    def reset(self) -> None:
        self._watch_timer.stop()
        self._leave_timer.stop()
        if self._hovered:
            self._hovered = False
            self._on_change(False)

    def _on_watch_tick(self) -> None:
        if not self._hovered:
            self._watch_timer.stop()
            return
        if self._is_locked():
            self._leave_timer.stop()
            return
        if self.cursor_in_visible_area():
            self._leave_timer.stop()
        else:
            self.on_leave()

    def _commit_leave(self) -> None:
        if self._is_locked() or self.cursor_in_visible_area():
            return
        self._hovered = False
        self._watch_timer.stop()
        self._on_change(False)
