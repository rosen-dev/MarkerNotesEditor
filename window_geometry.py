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
        for screen in QGuiApplication.screens():
            if screen.availableGeometry().intersects(frame):
                return True
        return False

    def restore(self) -> None:
        self._restoring = True
        try:
            saved = self._settings.value("geometry")
            restored = isinstance(saved, QByteArray) and not saved.isEmpty() and self._widget.restoreGeometry(saved)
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
        self._settings.setValue("geometry", self._widget.saveGeometry())
        self._settings.sync()
