from __future__ import annotations

import json
import sys
from dataclasses import asdict
from typing import Any

from backend.resolve_client import ResolveClient


def _handle(client: ResolveClient, req: dict[str, Any]) -> dict[str, Any]:
    cmd = req.get("cmd")
    if cmd == "poll":
        res = client.poll_current_marker()
        return {"ok": True, "data": asdict(res)}
    if cmd == "locate":
        res = client.locate_marker(req.get("draft") or {})
        return {"ok": True, "data": asdict(res)}
    if cmd == "check_draft_pos":
        pos = client.check_draft_position(req.get("draft") or {})
        return {"ok": True, "data": {"status": pos}}
    if cmd == "save":
        res = client.save_marker(
            req.get("draft") or {},
            str(req.get("name") or ""),
            str(req.get("markdown") or ""),
            require_at_position=bool(req.get("require_at_position")),
        )
        return {"ok": True, "data": asdict(res)}
    return {"ok": False, "error": f"unknown cmd: {cmd}"}


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    proto_out = sys.stdout
    if hasattr(proto_out, "reconfigure"):
        proto_out.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout = sys.stderr
    client = ResolveClient()
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            req = json.loads(text)
            resp = _handle(client, req)
        except Exception as exc:
            resp = {"ok": False, "error": str(exc)}
        proto_out.write(json.dumps(resp, ensure_ascii=True) + "\n")
        proto_out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
