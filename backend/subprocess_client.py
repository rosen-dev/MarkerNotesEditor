from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from backend.models import LocateResult, MarkerIdentity, PollResult, SaveResult
from backend.resolve_guard import check_resolve_window_state

ROOT = Path(__file__).resolve().parent.parent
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
        self._proc: subprocess.Popen[str] | None = None
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._proc_lock = threading.Lock()

    def _kill_proc(self) -> None:
        with self._proc_lock:
            proc = self._proc
            self._proc = None
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:
            pass
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.wait(timeout=1.0)
        except Exception:
            pass

    def close(self) -> None:
        self._kill_proc()

    def _ensure_proc(self) -> bool:
        if self._proc is not None and self._proc.poll() is None:
            return True
        self._kill_proc()
        self._lines = queue.Queue()
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        startupinfo = None
        if sys.platform.startswith("win"):
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_FORCEOFFFEEDBACK
        child_env = dict(os.environ)
        child_env["PYTHONUTF8"] = "1"
        child_env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "backend.resolve_rpc"],
                cwd=str(ROOT),
                env=child_env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=creationflags,
                startupinfo=startupinfo,
            )
        except Exception:
            return False
        self._proc = proc
        out_q = self._lines

        def reader() -> None:
            assert proc.stdout is not None
            try:
                for line in proc.stdout:
                    out_q.put(line)
            except Exception:
                pass
            finally:
                out_q.put(None)

        threading.Thread(target=reader, daemon=True).start()
        return True

    def _rpc(self, req: dict[str, Any], timeout: float) -> dict[str, Any] | None:
        if not self._ensure_proc():
            return None
        proc = self._proc
        if proc is None or proc.stdin is None:
            return None
        try:
            proc.stdin.write(json.dumps(req, ensure_ascii=True) + "\n")
            proc.stdin.flush()
            line = self._lines.get(timeout=timeout)
        except Exception:
            self._kill_proc()
            return None
        if not line:
            self._kill_proc()
            return None
        try:
            resp = json.loads(line)
        except json.JSONDecodeError:
            self._kill_proc()
            return None
        if not isinstance(resp, dict) or not resp.get("ok"):
            return None
        data = resp.get("data")
        return data if isinstance(data, dict) else None

    def _guard_state(self, wait_settle: bool = True) -> str:
        state = check_resolve_window_state()
        if state != "ready":
            self._ready_since = None
            self._kill_proc()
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

        data = self._rpc({"cmd": "poll"}, POLL_TIMEOUT_SEC)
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
        data = self._rpc({"cmd": "locate", "draft": draft}, LOCATE_TIMEOUT_SEC)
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
        data = self._rpc({"cmd": "check_draft_pos", "draft": draft}, POLL_TIMEOUT_SEC)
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
        data = self._rpc(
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
