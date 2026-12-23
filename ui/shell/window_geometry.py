from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import QByteArray, QRect, QSettings, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget


def default_settings_path() -> Path:
    base = os.getenv("LOCALAPPDATA")
    if base:
        return Path(base) / "MarkerNotesEditor" / "window.ini"
    return Path.home() / ".marker_notes_editor" / "window.ini"


def _parse_rect(raw: object) -> QRect | None:
    if not isinstance(raw, str):
        return None
    parts = raw.split(",")
    if len(parts) != 4:
        return None
    try:
        x, y, w, h = (int(p.strip()) for p in parts)
    except ValueError:
        return None
    if w <= 0 or h <= 0:
        return None
    return QRect(x, y, w, h)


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
                max(geo.y(), geo.y() + (geo.height() - self._widget.height()) // 2),
            )

    def is_on_any_screen(self) -> bool:
        frame = self._widget.frameGeometry()
        return any(screen.availableGeometry().intersects(frame) for screen in QGuiApplication.screens())

    def restore(self, chrome_top: int = 0, chrome_height: int = 0) -> None:
        self._restoring = True
        try:
            restored = False
            rect = _parse_rect(self._settings.value("window_rect"))
            if rect is not None:
                w = max(self._widget.minimumWidth(), rect.width())
                h = max(self._widget.minimumHeight(), rect.height())
                self._widget.setGeometry(rect.x(), rect.y(), w, h)
                restored = True
            else:
                ed = _parse_rect(self._settings.value("editor_rect"))
                if ed is not None:
                    w = max(self._widget.minimumWidth(), ed.width())
                    h = max(self._widget.minimumHeight(), ed.height() + chrome_height)
                    self._widget.setGeometry(ed.x(), ed.y() - chrome_top, w, h)
                    restored = True
                else:
                    saved = self._settings.value("geometry")
                    restored = (
                        isinstance(saved, QByteArray)
                        and not saved.isEmpty()
                        and self._widget.restoreGeometry(saved)
                    )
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
        self._settings.setValue("window_rect", f"{r.x()},{r.y()},{r.width()},{r.height()}")
        self._settings.sync()
