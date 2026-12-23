from __future__ import annotations

import contextlib
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


class RpcTransport:
    def __init__(self, module: str = "backend.resolve_rpc") -> None:
        self._module = module
        self._proc: subprocess.Popen[str] | None = None
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._lock = threading.Lock()

    @property
    def is_alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def close(self) -> None:
        with self._lock:
            proc = self._proc
            self._proc = None
        if proc is None:
            return
        with contextlib.suppress(Exception):
            if proc.stdin:
                proc.stdin.close()
        with contextlib.suppress(Exception):
            proc.kill()
        with contextlib.suppress(Exception):
            proc.wait(timeout=1.0)

    def _ensure_proc(self) -> bool:
        if self.is_alive:
            return True
        self.close()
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
                [sys.executable, "-m", self._module],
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

    def call(self, req: dict[str, Any], timeout: float) -> dict[str, Any] | None:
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
            self.close()
            return None
        if not line:
            self.close()
            return None
        try:
            resp = json.loads(line)
        except json.JSONDecodeError:
            self.close()
            return None
        if not isinstance(resp, dict) or not resp.get("ok"):
            return None
        data = resp.get("data")
        return data if isinstance(data, dict) else None
