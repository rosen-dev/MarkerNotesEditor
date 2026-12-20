from __future__ import annotations

import queue
import threading
from typing import Any

from PyQt6.QtCore import QObject, pyqtSignal


class ResolveWorker(QObject):
    poll_done = pyqtSignal(object)
    locate_done = pyqtSignal(object)
    draft_pos_done = pyqtSignal(str)
    save_done = pyqtSignal(object, object, bool)

    def __init__(self, client: Any) -> None:
        super().__init__()
        self._client = client
        self._queue: queue.Queue[tuple[str, Any] | None] = queue.Queue()
        self._poll_pending = False
        self._pos_pending = False
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def request_poll(self) -> None:
        with self._lock:
            if self._poll_pending:
                return
            self._poll_pending = True
        self._queue.put(("poll", None))

    def request_locate(self, draft: dict[str, Any]) -> None:
        self._queue.put(("locate", dict(draft)))

    def request_check_draft_pos(self, draft: dict[str, Any]) -> None:
        with self._lock:
            if self._pos_pending:
                return
            self._pos_pending = True
        self._queue.put(("check_draft_pos", dict(draft)))

    def request_save(self, draft: dict[str, Any], is_draft_confirm: bool) -> None:
        self._queue.put(("save", (dict(draft), is_draft_confirm)))

    def stop(self) -> None:
        self._queue.put(None)
        self._thread.join(timeout=1.5)

    def _loop(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            kind, payload = item
            if kind == "poll":
                try:
                    res = self._client.poll_current_marker()
                finally:
                    with self._lock:
                        self._poll_pending = False
                self.poll_done.emit(res)
            elif kind == "locate":
                res = self._client.locate_marker(payload)
                self.locate_done.emit(res)
            elif kind == "check_draft_pos":
                try:
                    pos = self._client.check_draft_position(payload)
                finally:
                    with self._lock:
                        self._pos_pending = False
                self.draft_pos_done.emit(pos)
            elif kind == "save":
                draft, is_draft_confirm = payload
                res = self._client.save_marker(
                    draft,
                    draft["name"],
                    draft["markdown"],
                    require_at_position=is_draft_confirm,
                )
                self.save_done.emit(res, draft, is_draft_confirm)
