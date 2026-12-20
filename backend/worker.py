from __future__ import annotations

import queue
import threading
from typing import Any

from PyQt6.QtCore import QObject, pyqtSignal

from backend.resolve_client import ResolveClient


class ResolveWorker(QObject):
    poll_done = pyqtSignal(object)
    locate_done = pyqtSignal(object)
    save_done = pyqtSignal(object, object, bool)

    def __init__(self, client: ResolveClient) -> None:
        super().__init__()
        self._client = client
        self._queue: queue.Queue[tuple[str, Any] | None] = queue.Queue()
        self._poll_pending = False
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
            elif kind == "save":
                draft, is_draft_confirm = payload
                res = self._client.save_marker(draft, draft["name"], draft["markdown"])
                self.save_done.emit(res, draft, is_draft_confirm)
