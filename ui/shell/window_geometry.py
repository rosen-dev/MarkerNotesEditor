from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import QByteArray, QSettings, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget


def default_settings_path() -> Path:
    base = os.getenv("LOCALAPPDATA")
    if base:
        return Path(base) / "MarkerNotesEditor" / "window.ini"
    return Path.home() / ".marker_notes_editor" / "window.ini"


def _parse_ints(raw: object, count: int) -> tuple[int, ...] | None:
    if not isinstance(raw, str):
        return None
    parts = raw.split(",")
    if len(parts) != count:
        return None
    try:
        vals = tuple(int(p.strip()) for p in parts)
    except ValueError:
        return None
    if vals[2] <= 0:
        return None
    return vals


class WindowGeometryStore:
    def __init__(self, widget: QWidget, settings_path: Path | None = None) -> None:
        self._widget = widget
        self._restoring = False
        cfg_path = settings_path or default_settings_path()
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        self._settings = QSettings(str(cfg_path), QSettings.Format.IniFormat)
        self._timer = QTimer(widget)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self.save_now)

    def center_on_primary_screen(self) -> None:
        if screen := QGuiApplication.primaryScreen():
            geo = screen.availableGeometry()
            self._widget.move(
                max(geo.x(), geo.x() + (geo.width() - self._widget.width()) // 2),
                max(geo.y(), geo.y() + (geo.height() - self._widget.height()) // 3),
            )

    def is_on_any_screen(self) -> bool:
        frame = self._widget.frameGeometry()
        return any(screen.availableGeometry().intersects(frame) for screen in QGuiApplication.screens())

    def restore(self, chrome_top: int = 0) -> None:
        self._restoring = True
        try:
            min_w = self._widget.minimumWidth()
            min_h = self._widget.minimumHeight()
            restored = False
            bounds = _parse_ints(self._settings.value("window_bounds"), 3)
            if bounds is not None:
                x, y, w = bounds
                self._widget.setGeometry(x, y, max(min_w, w), min_h)
                restored = True
            else:
                rect = _parse_ints(self._settings.value("window_rect"), 4)
                if rect is not None:
                    x, y, w, _ = rect
                    self._widget.setGeometry(x, y, max(min_w, w), min_h)
                    restored = True
                else:
                    ed = _parse_ints(self._settings.value("editor_rect"), 4)
                    if ed is not None:
                        x, y, w, _ = ed
                        self._widget.setGeometry(x, y - chrome_top, max(min_w, w), min_h)
                        restored = True
                    else:
                        saved = self._settings.value("geometry")
                        if (
                            isinstance(saved, QByteArray)
                            and not saved.isEmpty()
                            and self._widget.restoreGeometry(saved)
                        ):
                            self._widget.resize(max(min_w, self._widget.width()), min_h)
                            restored = True
            if not restored or not self.is_on_any_screen():
                self.center_on_primary_screen()
        finally:
            self._restoring = False

    def schedule_save(self) -> None:
        if not self._restoring and self._widget.isVisible() and not self._widget.isMinimized():
            self._timer.start()

    def save_now(self) -> None:
        self._timer.stop()
        if self._restoring or self._widget.isMinimized():
            return
        r = self._widget.geometry()
        self._settings.setValue("window_bounds", f"{r.x()},{r.y()},{r.width()}")
        self._settings.remove("window_rect")
        self._settings.remove("editor_rect")
        self._settings.remove("geometry")
        self._settings.sync()
