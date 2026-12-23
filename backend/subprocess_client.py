from __future__ import annotations

import time
from typing import Any

from backend.models import LocateResult, MarkerIdentity, PollResult, SaveResult
from backend.resolve_guard import check_resolve_window_state
from backend.rpc_transport import RpcTransport

SETTLE_SECONDS = 1.2
POLL_TIMEOUT_SEC = 2.5
LOCATE_TIMEOUT_SEC = 6.0
SAVE_TIMEOUT_SEC = 8.0


def _decode_poll(data: dict[str, Any]) -> PollResult:
    raw_marker = data.get("marker")
    marker = MarkerIdentity(**raw_marker) if isinstance(raw_marker, dict) else None
    return PollResult(
        status=str(data.get("status") or "disconnected"),
        hint=str(data.get("hint") or ""),
        marker=marker,
        name=str(data.get("name") or ""),
        markdown=str(data.get("markdown") or ""),
    )


class SubprocessResolveClient:
    def __init__(self, settle_seconds: float = SETTLE_SECONDS) -> None:
        self._settle_seconds = settle_seconds
        self._ready_since: float | None = None
        self._transport = RpcTransport()

    @property
    def _proc(self):
        return self._transport._proc

    def close(self) -> None:
        self._transport.close()

    def _guard_state(self, wait_settle: bool = True) -> str:
        state = check_resolve_window_state()
        if state != "ready":
            self._ready_since = None
            self._transport.close()
            return state
        now = time.monotonic()
        if self._ready_since is None:
            self._ready_since = now
        if wait_settle and now - self._ready_since < self._settle_seconds:
            return "settling"
        return "ready"

    def poll_current_marker(self) -> PollResult:
        state = self._guard_state(wait_settle=True)
        if state == "not_running":
            return PollResult(status="disconnected", hint="未连接到 DaVinci Resolve")
        if state == "project_manager":
            return PollResult(status="no_project", hint="请在 DaVinci Resolve 中打开项目")
        if state in ("starting", "settling"):
            return PollResult(status="no_project", hint="等待 DaVinci Resolve 就绪…")

        data = self._transport.call({"cmd": "poll"}, POLL_TIMEOUT_SEC)
        if data is None:
            return PollResult(status="disconnected", hint="未连接到 DaVinci Resolve")
        return _decode_poll(data)

    def locate_marker(self, draft: dict[str, Any]) -> LocateResult:
        state = self._guard_state(wait_settle=False)
        project_name = str(draft.get("project_name") or "")
        if state == "not_running":
            return LocateResult(status="disconnected", message="未连接到 DaVinci Resolve")
        if state in ("project_manager", "starting"):
            return LocateResult(
                status="mismatch",
                project_name=project_name,
                message=f"当前项目不匹配，请先在 DaVinci 打开《{project_name}》",
            )
        data = self._transport.call({"cmd": "locate", "draft": draft}, LOCATE_TIMEOUT_SEC)
        if data is None:
            return LocateResult(status="disconnected", project_name=project_name, message="DaVinci 响应超时")
        return LocateResult(
            status=str(data.get("status") or "error"),
            project_name=str(data.get("project_name") or project_name),
            message=str(data.get("message") or ""),
        )

    def check_draft_position(self, draft: dict[str, Any]) -> str:
        state = self._guard_state(wait_settle=False)
        if state == "not_running":
            return "disconnected"
        if state in ("project_manager", "starting"):
            return "mismatch"
        data = self._transport.call({"cmd": "check_draft_pos", "draft": draft}, POLL_TIMEOUT_SEC)
        if data is None:
            return "disconnected"
        return str(data.get("status") or "moved")

    def save_marker(
        self,
        draft: dict[str, Any],
        name: str,
        markdown: str,
        require_at_position: bool = False,
    ) -> SaveResult:
        state = self._guard_state(wait_settle=False)
        project_name = str(draft.get("project_name") or "")
        if state == "not_running":
            return SaveResult(ok=False, reason="disconnected", error="未连接到 DaVinci Resolve")
        if state in ("project_manager", "starting"):
            return SaveResult(
                ok=False,
                reason="mismatch",
                error=f"当前项目不匹配，请先在 DaVinci 打开《{project_name}》",
            )
        data = self._transport.call(
            {
                "cmd": "save",
                "draft": draft,
                "name": name,
                "markdown": markdown,
                "require_at_position": require_at_position,
            },
            SAVE_TIMEOUT_SEC,
        )
        if data is None:
            return SaveResult(ok=False, reason="disconnected", error="DaVinci 响应超时，已锁定本地草稿")
        return SaveResult(
            ok=bool(data.get("ok")),
            reason=str(data.get("reason") or ""),
            error=str(data.get("error") or ""),
        )
