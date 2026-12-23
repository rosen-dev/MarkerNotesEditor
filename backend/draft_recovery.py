from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject, QTimer

from backend.draft_store import DraftStore
from backend.models import LocateResult, target_label
from backend.worker import ResolveWorker

DRAFT_WATCH_INTERVAL_MS = 200


class DraftRecovery(QObject):
    def __init__(
        self,
        parent: QObject,
        window: Any,
        worker: ResolveWorker,
        draft_store: DraftStore,
        is_saving: Callable[[], bool],
        on_confirm_save: Callable[[dict[str, Any]], None],
        on_discarded: Callable[[], None],
        on_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._window = window
        self._worker = worker
        self._draft_store = draft_store
        self._is_saving = is_saving
        self._on_confirm_save = on_confirm_save
        self._on_discarded = on_discarded
        self._on_status = on_status

        self.draft: dict[str, Any] | None = None
        self.located = False
        self.locating = False

        self._watch_timer = QTimer(self)
        self._watch_timer.setInterval(DRAFT_WATCH_INTERVAL_MS)
        self._watch_timer.timeout.connect(self._on_watch_tick)

        worker.locate_done.connect(self._on_locate_done)
        worker.draft_pos_done.connect(self._on_pos_done)

    @property
    def active(self) -> bool:
        return self.draft is not None

    def stop(self) -> None:
        self._watch_timer.stop()

    def load_pending(self) -> dict[str, Any] | None:
        return self._draft_store.load()

    def show_banner(self, step: str, project: str = "") -> None:
        if self.draft is None:
            return
        proj = (project or str(self.draft.get("project_name") or "")) if step == "mismatch" else ""
        self._window.show_draft_banner(step, target=target_label(self.draft), project=proj)

    def enter(self, draft: dict[str, Any], step: str, persist: bool = False) -> None:
        self._watch_timer.stop()
        self.located = False
        self.draft = draft
        if persist:
            try:
                self._draft_store.save(draft)
            except OSError as exc:
                self._window.show_toast(f"草稿写入失败：{exc}", 4000)
        self._window.set_note(str(draft.get("name") or ""), str(draft.get("markdown") or ""))
        self.show_banner(step)
        self._window.show_passive()
        self._on_status("存在未保存草稿")

    def clear_after_save(self) -> None:
        self._watch_timer.stop()
        self._draft_store.clear()
        self.draft = None
        self.located = False
        self._window.hide_draft_banner()
        self._window.show_toast("已写回原 Marker")

    def request_locate(self) -> None:
        if self.draft is None or self._is_saving() or self.locating:
            return
        self._watch_timer.stop()
        self.located = False
        self.locating = True
        self._window.show_saving("正在定位到原 Marker…")
        self._worker.request_locate(self.draft)

    def _on_locate_done(self, res: LocateResult) -> None:
        self.locating = False
        self._window.hide_saving()
        if self.draft is None:
            return
        if res.status == "located":
            self.located = True
            self.show_banner("located")
            self._watch_timer.start()
            return
        self.located = False
        step = "mismatch" if res.status == "mismatch" else "unlocated"
        self.show_banner(step, res.project_name)
        if res.message:
            self._window.show_toast(res.message, 3000)

    def _on_watch_tick(self) -> None:
        if self.draft is None or not self.located or self._is_saving() or self.locating:
            self._watch_timer.stop()
            return
        self._worker.request_check_draft_pos(self.draft)

    def _on_pos_done(self, pos: str) -> None:
        if self.draft is None or not self.located or self._is_saving() or self.locating:
            return
        if pos == "at_target":
            return
        self.located = False
        self._watch_timer.stop()
        self.show_banner("mismatch" if pos == "mismatch" else "unlocated")

    def request_confirm_save(self) -> None:
        if self.draft is not None and self.located and not self._is_saving() and not self.locating:
            self._on_confirm_save(self.draft)

    def request_discard(self) -> None:
        if self.draft is None or self._is_saving() or self.locating:
            return
        self._watch_timer.stop()
        self.located = False
        self._draft_store.clear()
        self.draft = None
        self._window.hide_draft_banner()
        self._window.show_toast("已放弃草稿")
        self._on_discarded()
