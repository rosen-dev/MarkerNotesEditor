from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtGui import (
    QCloseEvent,
    QEnterEvent,
    QHideEvent,
    QMoveEvent,
    QPaintEvent,
    QResizeEvent,
    QSurfaceFormat,
)
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

from ui.shell.auto_height import WindowAutoHeight
from ui.shell.resize_overlay import WindowResizeController
from ui.shell.web_host import WebViewHost
from ui.shell.window_bridge import AppBridge, MouseActivateFilter
from ui.shell.window_chrome import (
    TOP_BAR_HEIGHT,
    WindowChromeMask,
    WindowHoverTracker,
)
from ui.shell.window_geometry import WindowGeometryStore
from ui.shell.window_zorder import apply_window_topmost

UI_INDEX = Path(__file__).resolve().parent.parent / "index.html"


def configure_surface_format() -> None:
    fmt = QSurfaceFormat.defaultFormat()
    fmt.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(fmt)


class MarkerNotesWindow(QWidget):
    ui_ready = pyqtSignal()
    note_changed = pyqtSignal(str, str)
    composition_changed = pyqtSignal(bool)
    window_activated = pyqtSignal()
    window_deactivated = pyqtSignal()
    close_requested = pyqtSignal()
    window_closed = pyqtSignal()
    draft_locate_requested = pyqtSignal()
    draft_confirm_save_requested = pyqtSignal()
    draft_discard_requested = pyqtSignal()

    def __init__(self, settings_path: Path | None = None) -> None:
        super().__init__()
        self._allow_close = False
        self._in_close_event = False
        self._chrome_pinned = False
        self._minimal_ui: bool | None = None
        self._topmost = False
        self._behind_hwnd = 0
        self._topmost_applied: bool | None = None

        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("Marker Notes Editor")

        self._chrome = WindowChromeMask(self)
        self._chrome.apply_initial_size()
        self._geometry = WindowGeometryStore(self, settings_path=settings_path)
        self._geometry.restore(chrome_top=TOP_BAR_HEIGHT)

        self.bridge = AppBridge(self)
        self._web = WebViewHost(self, self.bridge, UI_INDEX)
        self.web_view = self._web.view
        self.web_page = self._web.page
        self.channel = self._web.channel

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.web_view)

        self._hover = WindowHoverTracker(
            self,
            is_masked=lambda: self._chrome.is_masked,
            is_locked=self._is_hover_locked,
            on_change=lambda _hovered: self._sync_minimal_ui(),
        )
        self._resize_ctrl = WindowResizeController(
            self,
            source=self.web_view,
            set_resizing_class=lambda active: self._web.set_body_class("ui-resizing", active),
            on_state_change=self._on_resize_state_change,
        )
        self._auto_height = WindowAutoHeight(
            self,
            is_suspended=lambda: self._resize_ctrl.is_active,
        )

        self._native_filter: MouseActivateFilter | None = None
        if sys.platform.startswith("win"):
            if app := QApplication.instance():
                self._native_filter = MouseActivateFilter(
                    get_hwnd=self._native_hwnd,
                    is_hovered=lambda: self._hover.is_hovered,
                    on_mouse_move=self._hover.on_enter,
                    on_enter_size_move=self._resize_ctrl.on_enter_size_move,
                    on_exit_size_move=self._resize_ctrl.on_exit_size_move,
                )
                app.installNativeEventFilter(self._native_filter)

    def _native_hwnd(self) -> int:
        if self.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
            return int(self.winId())
        return 0

    @property
    def _ui_is_ready(self) -> bool:
        return self._web.is_ready

    @property
    def is_minimal_ui(self) -> bool:
        return bool(self._minimal_ui)

    def _handle_ui_ready(self) -> None:
        if not self._web.mark_ready():
            return
        self._sync_minimal_ui(immediate=not self.isVisible())
        self.ui_ready.emit()

    def _is_hover_locked(self) -> bool:
        return (
            self._resize_ctrl.is_active
            or self._chrome_pinned
            or self._web.is_draft_locked
            or bool(QApplication.mouseButtons())
        )

    def _should_be_minimal(self) -> bool:
        return (
            not self._hover.is_hovered
            and not self._web.is_draft_locked
            and not self._resize_ctrl.is_active
            and not self._chrome_pinned
        )

    def _apply_minimal_ui(self, minimal: bool, immediate: bool = False) -> None:
        self._chrome.set_minimal(minimal, immediate=immediate)
        if self._minimal_ui is minimal:
            return
        self._minimal_ui = minimal
        self._web.set_body_class("ui-minimal", minimal)

    def _sync_minimal_ui(self, immediate: bool = False) -> None:
        self._apply_minimal_ui(self._should_be_minimal(), immediate=immediate)

    def _on_resize_state_change(self) -> None:
        self._sync_minimal_ui()
        if not self._resize_ctrl.is_active:
            self._auto_height.sync()
            self._hover.recheck()

    def _set_content_height(self, editor_height: int, extra_height: int) -> None:
        self._auto_height.update(editor_height, extra_height)

    def _set_chrome_pinned(self, pinned: bool) -> None:
        value = bool(pinned)
        if self._chrome_pinned == value:
            return
        self._chrome_pinned = value
        self._sync_minimal_ui()
        if not value:
            self._hover.recheck()

    def _start_system_drag(self) -> None:
        self._resize_ctrl.start_drag()

    def _start_system_resize(self, edge_flags: Qt.Edge) -> None:
        if not self.is_minimal_ui:
            self._resize_ctrl.start_resize(edge_flags)

    def set_note(self, name: str, markdown: str) -> None:
        self._web.set_note(name, markdown)

    def clear_note(self, hint: str = "") -> None:
        self._web.clear_note(hint)

    def get_note(self, callback: Callable[[str, str], None]) -> None:
        self._web.get_note(callback)

    def get_note_snapshot(self, callback: Callable[[str, str, bool], None]) -> None:
        self._web.get_note_snapshot(callback)

    def set_readonly(self, readonly: bool) -> None:
        self._web.set_readonly(readonly)

    def show_saving(self, text: str = "") -> None:
        self._web.show_saving(text)

    def hide_saving(self) -> None:
        self._web.hide_saving()

    def show_draft_banner(
        self,
        step: str,
        target: str = "",
        project: str = "",
        message: str = "",
    ) -> None:
        self._web.show_draft_banner(step, target, project, message)
        self._sync_minimal_ui()

    def hide_draft_banner(self) -> None:
        self._web.hide_draft_banner()
        self._sync_minimal_ui()
        self._hover.recheck()

    def show_toast(self, message: str, duration_ms: int = 1500) -> None:
        self._web.show_toast(message, duration_ms)

    def _apply_topmost(self) -> None:
        hwnd = self._native_hwnd()
        if not hwnd:
            return
        apply_window_topmost(hwnd, self._topmost, self._behind_hwnd)
        self._topmost_applied = self._topmost

    def set_topmost(self, enabled: bool, behind_hwnd: int = 0) -> None:
        want = bool(enabled)
        self._topmost = want
        self._behind_hwnd = 0 if want else int(behind_hwnd or 0)
        if not self.isVisible() or self.isMinimized():
            return
        if want:
            if self._topmost_applied is not True:
                self._apply_topmost()
        elif self._topmost_applied is not False:
            self._apply_topmost()

    def show_passive(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self._sync_minimal_ui()
            return
        if self.isMinimized():
            self.hide()
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self._auto_height.sync()
        self._sync_minimal_ui(immediate=True)
        self.show()
        self._apply_topmost()

    def show_active(self) -> None:
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self._auto_height.sync()
        self._sync_minimal_ui(immediate=True)
        self._topmost = True
        self._behind_hwnd = 0
        self.show()
        self.raise_()
        self.activateWindow()
        self._apply_topmost()

    def activate_for_edit(self) -> None:
        self.show_active()
        self.web_view.setFocus()
        self._web.focus_editor_end()

    def hide_window(self) -> None:
        if self.isVisible():
            self.hide()

    def allow_close(self) -> None:
        self._allow_close = True
        if not self._in_close_event:
            self.close()

    def _finalize_close(self, event: QCloseEvent) -> None:
        self._resize_ctrl.abort()
        self._hover.reset()
        self._geometry.save_now()
        if self._native_filter is not None:
            if app := QApplication.instance():
                app.removeNativeEventFilter(self._native_filter)
            self._native_filter = None
        event.accept()
        self.window_closed.emit()

    def enterEvent(self, event: QEnterEvent) -> None:
        super().enterEvent(event)
        self._hover.on_enter()

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._hover.on_leave()

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self._chrome_pinned = False
        self._topmost_applied = None
        self._hover.reset()
        self._resize_ctrl.abort()

    def paintEvent(self, event: QPaintEvent) -> None:
        self._resize_ctrl.paint_backdrop()

    def moveEvent(self, event: QMoveEvent) -> None:
        super().moveEvent(event)
        self._resize_ctrl.sync_geometry(self.width(), self.height())
        if not self._resize_ctrl.is_active:
            self._auto_height.sync()
        self._geometry.schedule_save()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._resize_ctrl.sync_geometry(self.width(), self.height())
        self._chrome.update_mask()
        if not self._auto_height.is_applying:
            self._geometry.schedule_save()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                self.web_view.setFocus()
                self.window_activated.emit()
            else:
                if self._chrome_pinned:
                    self._chrome_pinned = False
                    self._sync_minimal_ui()
                    self._hover.recheck()
                self.window_deactivated.emit()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._allow_close or self.receivers(self.close_requested) == 0:
            self._finalize_close(event)
            return
        self._in_close_event = True
        try:
            self.close_requested.emit()
        finally:
            self._in_close_event = False
        if self._allow_close:
            self._finalize_close(event)
            return
        event.ignore()
