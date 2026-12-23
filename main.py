from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from app_icon import build_app_icon
from backend.controller import MarkerNotesController
from tray import SystemTrayController
from window import MarkerNotesWindow, UI_INDEX


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Marker Notes Editor")
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    icon = build_app_icon()
    app.setWindowIcon(icon)

    if not UI_INDEX.exists():
        raise FileNotFoundError(f"UI entry file not found: {UI_INDEX}")

    window = MarkerNotesWindow()
    tray = SystemTrayController(window, icon)
    controller = MarkerNotesController(window, on_status=tray.set_status)
    tray.set_can_hide(controller.can_hide)
    window.window_closed.connect(app.quit)
    app.aboutToQuit.connect(controller.shutdown)
    app.aboutToQuit.connect(tray.hide)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
