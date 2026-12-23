from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject, QTimer

from backend.draft_recovery import DraftRecovery
from backend.draft_store import DraftStore
from backend.models import MarkerIdentity, PollResult, SaveResult, draft_from_marker
from backend.resolve_loader import norm_lf
from backend.subprocess_client import SubprocessResolveClient
from backend.worker import ResolveWorker

FAST_POLL_INTERVAL_MS = 80
IDLE_POLL_INTERVAL_MS = 500
DEFAULT_AUTOSAVE_DEBOUNCE_MS = 1000


def _autosave_delay_ms() -> int:
    raw = os.getenv("MARKER_SAVE_DELAY_MS", "").strip()
    if raw:
        try:
            val = int(raw)
            if val >= 100:
                return val
        except ValueError:
            pass
    return DEFAULT_AUTOSAVE_DEBOUNCE_MS


def _norm_md(markdown: str) -> str:
    return norm_lf(markdown).rstrip("\n")


class MarkerNotesController(QObject):
    def __init__(
        self,
        window: Any,
        client: Any | None = None,
        draft_store: DraftStore | None = None,
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._client = client or SubprocessResolveClient()
        self._on_status = on_status
        self._worker = ResolveWorker(self._client)

        self._ready = False
        self._saving = False
        self._dirty = False
        self._close_after_save = False
        self._awaiting_snapshot = False
        self._active_marker: MarkerIdentity | None = None
        self._last_saved: tuple[str, str] = ("", "")
        self._last_empty_hint: str | None = None

        self._recovery = DraftRecovery(
            parent=self,
            window=window,
            worker=self._worker,
            draft_store=draft_store or DraftStore(),
            is_saving=lambda: self._saving,
            on_confirm_save=lambda draft: self._begin_save(draft, is_draft_confirm=True),
            on_discarded=self._resume_after_discard,
            on_status=self._notify_status,
        )

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(IDLE_POLL_INTERVAL_MS)
        self._poll_timer.timeout.connect(self._on_poll_tick)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(_autosave_delay_ms())
        self._save_timer.timeout.connect(lambda: self._flush_current_note(close_after=False))

        window.ui_ready.connect(self._on_ui_ready)
        window.note_changed.connect(self._on_note_changed)
        window.window_deactivated.connect(self._on_window_deactivated)
        window.close_requested.connect(self._on_close_requested)
        window.draft_locate_requested.connect(self._on_draft_locate)
        window.draft_confirm_save_requested.connect(self._on_draft_confirm_save)
        window.draft_discard_requested.connect(self._on_draft_discard)

        self._worker.poll_done.connect(self._on_poll_done)
        self._worker.save_done.connect(self._on_save_done)

    @property
    def _draft(self) -> dict[str, Any] | None:
        return self._recovery.draft

    @property
    def _draft_located(self) -> bool:
        return self._recovery.located

    def shutdown(self) -> None:
        self._poll_timer.stop()
        self._recovery.stop()
        self._save_timer.stop()
        close_fn = getattr(self._client, "close", None)
        if callable(close_fn):
            close_fn()
        self._worker.stop()

    def can_hide(self) -> bool:
        return not self._busy()

    def _notify_status(self, text: str) -> None:
        if self._on_status is not None:
            self._on_status(text)

    def _busy(self) -> bool:
        return self._recovery.active or self._saving or self._recovery.locating

    def _on_ui_ready(self) -> None:
        self._ready = True
        pending_draft = self._recovery.load_pending()
        if pending_draft is not None:
            self._enter_draft_mode(pending_draft, step="unlocated", persist=False)
            return
        self._show_empty("正在连接 DaVinci Resolve…")
        self._poll_timer.start()
        self._worker.request_poll()

    def _show_empty(self, hint: str) -> None:
        if self._last_empty_hint == hint and self._active_marker is None:
            return
        self._active_marker = None
        self._last_saved = ("", "")
        self._last_empty_hint = hint
        self._dirty = False
        self._save_timer.stop()
        self._window.clear_note(hint)
        self._window.hide_window()
        self._notify_status(hint)

    def _enter_draft_mode(self, draft: dict[str, Any], step: str, persist: bool) -> None:
        self._poll_timer.stop()
        self._save_timer.stop()
        self._dirty = False
        self._active_marker = None
        self._last_empty_hint = None
        self._recovery.enter(draft, step=step, persist=persist)

    def _resume_after_discard(self) -> None:
        self._dirty = False
        self._active_marker = None
        self._last_saved = ("", "")
        self._last_empty_hint = None
        self._poll_timer.start()
        self._worker.request_poll()

    def _set_poll_interval(self, interval_ms: int) -> None:
        if self._poll_timer.interval() != interval_ms:
            self._poll_timer.setInterval(interval_ms)

    def _on_poll_tick(self) -> None:
        if self._ready and not self._busy():
            self._worker.request_poll()

    def _on_poll_done(self, res: PollResult) -> None:
        if not self._ready or self._busy():
            return
        self._set_poll_interval(
            FAST_POLL_INTERVAL_MS if res.status in ("ok", "no_marker") else IDLE_POLL_INTERVAL_MS
        )
        if self._dirty:
            moved = res.status != "ok" or res.marker is None or (
                self._active_marker is not None and res.marker.key != self._active_marker.key
            )
            if moved:
                self._flush_current_note(close_after=False)
            return

        if res.status != "ok" or res.marker is None:
            self._show_empty(res.hint or "当前帧无 Timeline Marker")
            return

        if (
            self._active_marker is not None
            and res.marker.key == self._active_marker.key
            and _norm_md(res.markdown) == self._last_saved[1]
            and res.name == self._last_saved[0]
            and self._last_empty_hint is None
        ):
            return

        self._active_marker = res.marker
        self._last_saved = (res.name, _norm_md(res.markdown))
        self._last_empty_hint = None
        self._window.set_note(res.name, res.markdown)
        self._window.show_passive()
        self._notify_status(res.name or res.marker.timecode)

    def _on_note_changed(self, name: str, markdown: str) -> None:
        if not self._ready or self._active_marker is None or self._busy():
            return
        if name == self._last_saved[0] and _norm_md(markdown) == self._last_saved[1]:
            self._dirty = False
            self._save_timer.stop()
            return
        self._dirty = True
        self._save_timer.start()

    def _on_window_deactivated(self) -> None:
        if os.getenv("MARKER_DISABLE_BLUR_SAVE") == "1":
            return
        if self._ready and self._active_marker is not None and not self._busy():
            self._flush_current_note(close_after=False)

    def _on_close_requested(self) -> None:
        if self._recovery.active or not self._ready or (self._active_marker is None and not self._saving):
            self._window.allow_close()
            return
        if self._saving:
            self._close_after_save = True
            return
        self._flush_current_note(close_after=True)

    def _flush_current_note(self, close_after: bool) -> None:
        if self._awaiting_snapshot:
            self._close_after_save = self._close_after_save or close_after
            return
        if self._active_marker is None or self._busy():
            if close_after and not self._saving:
                self._window.allow_close()
            return
        self._save_timer.stop()
        self._awaiting_snapshot = True
        marker = self._active_marker

        def on_snapshot(name: str, markdown: str) -> None:
            self._awaiting_snapshot = False
            should_close = close_after or self._close_after_save
            if self._busy() or self._active_marker != marker:
                if should_close and not self._saving:
                    self._window.allow_close()
                return
            if name == self._last_saved[0] and _norm_md(markdown) == self._last_saved[1]:
                self._dirty = False
                if should_close:
                    self._close_after_save = False
                    self._window.allow_close()
                return
            self._close_after_save = should_close
            self._begin_save(draft_from_marker(marker, name, markdown), is_draft_confirm=False)

        self._window.get_note(on_snapshot)

    def _begin_save(self, draft: dict[str, Any], is_draft_confirm: bool) -> None:
        self._poll_timer.stop()
        self._recovery.stop()
        self._save_timer.stop()
        self._saving = True
        self._window.show_saving("正在保存 Marker Notes，请勿操作")
        self._worker.request_save(draft, is_draft_confirm)

    def _on_save_done(self, res: SaveResult, draft: dict[str, Any], is_draft_confirm: bool) -> None:
        self._saving = False
        self._window.hide_saving()
        if res.ok:
            self._dirty = False
            self._last_saved = (str(draft["name"]), _norm_md(str(draft["markdown"])))
            if is_draft_confirm:
                self._recovery.clear_after_save()
                self._last_empty_hint = None
            if self._close_after_save:
                self._close_after_save = False
                self._window.allow_close()
                return
            self._poll_timer.start()
            self._worker.request_poll()
            return

        self._close_after_save = False
        step = "mismatch" if res.reason == "mismatch" else "unlocated"
        self._enter_draft_mode(draft, step=step, persist=True)
        self._window.show_toast(res.error or "保存失败，已锁定本地草稿", 3000)

    def _on_draft_locate(self) -> None:
        self._recovery.request_locate()

    def _on_draft_confirm_save(self) -> None:
        self._recovery.request_confirm_save()

    def _on_draft_discard(self) -> None:
        self._recovery.request_discard()
