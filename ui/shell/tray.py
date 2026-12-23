from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon


class SystemTrayController(QObject):
    def __init__(self, window: Any, icon: QIcon) -> None:
        super().__init__(window)
        self._window = window
        self._can_hide: Callable[[], bool] = lambda: True

        self._menu = QMenu()
        self._toggle_action = QAction("显示窗口", self._menu)
        self._toggle_action.triggered.connect(self._toggle_window)
        self._quit_action = QAction("退出", self._menu)
        self._quit_action.triggered.connect(self._window.close)
        self._menu.addAction(self._toggle_action)
        self._menu.addSeparator()
        self._menu.addAction(self._quit_action)
        self._menu.aboutToShow.connect(self._sync_menu)

        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip("Marker Notes Editor")
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    def set_can_hide(self, fn: Callable[[], bool]) -> None:
        self._can_hide = fn

    def set_status(self, text: str) -> None:
        tip = f"Marker Notes Editor - {text}" if text else "Marker Notes Editor"
        self._tray.setToolTip(tip)

    def hide(self) -> None:
        self._tray.hide()

    def _is_shown(self) -> bool:
        return bool(self._window.isVisible() and not self._window.isMinimized())

    def _sync_menu(self) -> None:
        self._toggle_action.setText("隐藏窗口" if self._is_shown() else "显示窗口")
        self._toggle_action.setEnabled(not self._is_shown() or self._can_hide())

    def _toggle_window(self) -> None:
        if self._is_shown():
            if self._can_hide():
                self._window.hide_window()
        else:
            self._window.show_active()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._toggle_window()
