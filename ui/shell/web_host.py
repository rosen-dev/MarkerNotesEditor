from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QColor
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QWidget


class WebViewHost:
    def __init__(self, parent: QWidget, bridge: object, index_path: Path) -> None:
        self._ready = False
        self._empty_locked = False
        self._draft_locked = False
        self._requested_readonly = False
        self._pending_js: list[tuple[str, Callable | None]] = []

        self.view = QWebEngineView(parent)
        self.view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.view.setStyleSheet("background: transparent;")
        self.page = self.view.page()
        self.page.setBackgroundColor(QColor(0, 0, 0, 0))

        settings = self.view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)

        self.channel = QWebChannel(self.page)
        self.channel.registerObject("appBridge", bridge)
        self.page.setWebChannel(self.channel)
        self.view.load(QUrl.fromLocalFile(str(index_path)))

    @property
    def is_ready(self) -> bool:
        return self._ready

    @property
    def is_draft_locked(self) -> bool:
        return self._draft_locked

    def _exec_js(self, script: str, callback: Callable | None = None) -> None:
        if callback is None:
            self.page.runJavaScript(script)
        else:
            self.page.runJavaScript(script, callback)

    def run_js(self, script: str, callback: Callable | None = None) -> None:
        if self._ready:
            self._exec_js(script, callback)
        else:
            self._pending_js.append((script, callback))

    def mark_ready(self) -> bool:
        if self._ready:
            return False
        self._ready = True
        pending = self._pending_js
        self._pending_js = []
        for script, callback in pending:
            self._exec_js(script, callback)
        return True

    def set_body_class(self, class_name: str, enabled: bool) -> None:
        flag = "true" if enabled else "false"
        self.run_js(f"document.body && document.body.classList.toggle('{class_name}', {flag});")

    def _apply_readonly(self) -> None:
        effective = self._empty_locked or self._draft_locked or self._requested_readonly
        flag = "true" if effective else "false"
        self.run_js(f"window.editorAPI && window.editorAPI.setReadonly({flag});")

    def set_note(self, name: str, markdown: str) -> None:
        self._empty_locked = False
        payload = json.dumps({"name": name, "markdown": markdown}, ensure_ascii=False)
        self.run_js(f"window.editorAPI && window.editorAPI.setNote({payload});")
        self._apply_readonly()

    def clear_note(self, hint: str = "") -> None:
        self._empty_locked = True
        encoded = json.dumps(hint, ensure_ascii=False)
        self.run_js(f"window.editorAPI && window.editorAPI.clearNote({encoded});")
        self._apply_readonly()

    def get_note(self, callback: Callable[[str, str], None]) -> None:
        def on_result(val: object) -> None:
            if isinstance(val, dict):
                name = val.get("name")
                markdown = val.get("markdown")
                callback(name if isinstance(name, str) else "", markdown if isinstance(markdown, str) else "")
            else:
                callback("", "")

        self.run_js("window.editorAPI ? window.editorAPI.getNote() : {name: '', markdown: ''}", on_result)

    def get_note_snapshot(self, callback: Callable[[str, str, bool], None]) -> None:
        def on_result(val: object) -> None:
            if isinstance(val, dict):
                name = val.get("name")
                markdown = val.get("markdown")
                composing = bool(val.get("composing"))
                callback(
                    name if isinstance(name, str) else "",
                    markdown if isinstance(markdown, str) else "",
                    composing,
                )
            else:
                callback("", "", False)

        self.run_js(
            "window.editorAPI ? Object.assign({composing: Boolean(window.editorAPI.isComposing && window.editorAPI.isComposing())}, window.editorAPI.getNote()) : {name: '', markdown: '', composing: false}",
            on_result,
        )

    def set_readonly(self, readonly: bool) -> None:
        self._requested_readonly = bool(readonly)
        self._apply_readonly()

    def focus_editor_end(self) -> None:
        self.run_js("window.editorAPI && window.editorAPI.focusEnd && window.editorAPI.focusEnd();")

    def show_saving(self, text: str = "") -> None:
        arg = json.dumps(text, ensure_ascii=False) if text else ""
        self.run_js(f"window.editorOverlay && window.editorOverlay.show({arg});")

    def hide_saving(self) -> None:
        self.run_js("window.editorOverlay && window.editorOverlay.hide();")

    def show_draft_banner(
        self,
        step: str,
        target: str = "",
        project: str = "",
        message: str = "",
    ) -> None:
        self._draft_locked = True
        self._apply_readonly()
        payload = json.dumps(
            {"step": step, "target": target, "project": project, "message": message},
            ensure_ascii=False,
        )
        self.run_js(f"window.draftBanner && window.draftBanner.show({payload});")

    def hide_draft_banner(self) -> None:
        self._draft_locked = False
        self.run_js("window.draftBanner && window.draftBanner.hide();")
        self._apply_readonly()

    def show_toast(self, message: str, duration_ms: int = 1500) -> None:
        msg = json.dumps(message, ensure_ascii=False)
        self.run_js(f"window.editorAPI && window.editorAPI.showToast({msg}, {int(duration_ms)});")
