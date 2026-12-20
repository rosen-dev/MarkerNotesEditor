from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from app_icon import build_app_icon
from backend.controller import MarkerNotesController
from window import MarkerNotesWindow, UI_INDEX


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Marker Notes Editor")
    app.setStyle("Fusion")
    app.setWindowIcon(build_app_icon())

    if not UI_INDEX.exists():
        raise FileNotFoundError(f"UI entry file not found: {UI_INDEX}")

    window = MarkerNotesWindow()
    controller = MarkerNotesController(window)
    app.aboutToQuit.connect(controller.shutdown)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
