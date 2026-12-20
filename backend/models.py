from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MarkerIdentity:
    project_id: str
    project_name: str
    timeline_id: str
    timeline_name: str
    frame_id: int
    timecode: str
    color: str
    duration: int
    custom_data: str
    old_name: str
    old_note: str

    @property
    def target_label(self) -> str:
        return f"{self.timeline_name} · {self.timecode}"

    @property
    def key(self) -> tuple[str, str, int]:
        return (self.project_id or self.project_name, self.timeline_id or self.timeline_name, self.frame_id)


@dataclass(frozen=True)
class PollResult:
    status: str
    hint: str = ""
    marker: MarkerIdentity | None = None
    name: str = ""
    markdown: str = ""


@dataclass(frozen=True)
class SaveResult:
    ok: bool
    reason: str = ""
    error: str = ""


@dataclass(frozen=True)
class LocateResult:
    status: str
    project_name: str = ""
    message: str = ""


def draft_from_marker(marker: MarkerIdentity, name: str, markdown: str) -> dict[str, Any]:
    return {
        "project_id": marker.project_id,
        "project_name": marker.project_name,
        "timeline_id": marker.timeline_id,
        "timeline_name": marker.timeline_name,
        "frame_id": marker.frame_id,
        "timecode": marker.timecode,
        "color": marker.color,
        "duration": marker.duration,
        "custom_data": marker.custom_data,
        "old_name": marker.old_name,
        "old_note": marker.old_note,
        "name": name,
        "markdown": markdown,
    }


def target_label(draft: dict[str, Any]) -> str:
    return f"{draft.get('timeline_name') or ''} · {draft.get('timecode') or ''}".strip(" ·")
