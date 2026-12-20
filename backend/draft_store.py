from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def default_draft_path() -> Path:
    base = os.getenv("LOCALAPPDATA")
    if base:
        return Path(base) / "MarkerNotesEditor" / "pending_draft.json"
    return Path.home() / ".marker_notes_editor" / "pending_draft.json"


class DraftStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_draft_path()

    def load(self) -> dict[str, Any] | None:
        if not self.path.is_file():
            return None
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict):
            return None
        required = ("project_name", "timeline_name", "frame_id", "timecode", "name", "markdown")
        if any(key not in data for key in required):
            return None
        return data

    def save(self, draft: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_path, self.path)

    def clear(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            return
        except OSError:
            return
