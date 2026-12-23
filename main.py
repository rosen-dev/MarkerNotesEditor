from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from backend.controller import MarkerNotesController
from ui.shell.app_icon import build_app_icon
from ui.shell.single_instance import SingleInstanceGuard
from ui.shell.tray import SystemTrayController
from ui.shell.window import MarkerNotesWindow, UI_INDEX, configure_surface_format


def main() -> int:
    configure_surface_format()
    app = QApplication(sys.argv)
    guard = SingleInstanceGuard(parent=app)
    if not guard.try_acquire():
        return 0
    app.setApplicationName("Marker Notes Editor")
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    icon = build_app_icon()
    app.setWindowIcon(icon)

    if not UI_INDEX.exists():
        raise FileNotFoundError(f"UI entry file not found: {UI_INDEX}")

    window = MarkerNotesWindow()
    guard.set_on_activate(window.show_active)
    tray = SystemTrayController(window, icon)
    controller = MarkerNotesController(window, on_status=tray.set_status)
    tray.set_can_hide(controller.can_hide)
    window.window_closed.connect(app.quit)
    app.aboutToQuit.connect(controller.shutdown)
    app.aboutToQuit.connect(tray.hide)
    app.aboutToQuit.connect(guard.close)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
