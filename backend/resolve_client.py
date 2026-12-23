from __future__ import annotations

import time
from typing import Any

from backend.models import LocateResult, MarkerIdentity, PollResult, SaveResult
from backend.resolve_loader import (
    add_marker,
    find_marker,
    norm_lf,
    project_matches,
    safe_str,
    timeline_fps,
    verify_marker,
)
from backend.resolve_session import ResolveSession
from backend.timecode import frame_to_tc, normalize_frame_key

MARKER_REFRESH_INTERVAL_SEC = 0.5


class ResolveClient:
    def __init__(self) -> None:
        self._session = ResolveSession()
        self._poll_cache: tuple[str, str, str, float, PollResult] | None = None

    @property
    def _resolve(self) -> Any | None:
        return self._session.resolve

    @_resolve.setter
    def _resolve(self, value: Any | None) -> None:
        self._session.resolve = value
        self._session._tl_meta_cache = None
        self._poll_cache = None

    def _invalidate_poll_cache(self) -> None:
        self._poll_cache = None

    def poll_current_marker(self) -> PollResult:
        resolve, project, timeline, err = self._session.get_project_and_timeline()
        if resolve is None:
            self._invalidate_poll_cache()
            return PollResult(status="disconnected", hint=err)
        if project is None:
            self._invalidate_poll_cache()
            return PollResult(status="no_project", hint=err)
        if timeline is None:
            self._invalidate_poll_cache()
            return PollResult(status="no_timeline", hint=err)

        try:
            project_id = safe_str(project, "GetUniqueId")
            timeline_id = safe_str(timeline, "GetUniqueId")
            current_tc = timeline.GetCurrentTimecode()
            if not current_tc:
                self._invalidate_poll_cache()
                return PollResult(status="no_marker", hint="当前页面无可用播放头")

            now = time.monotonic()
            cached = self._poll_cache
            if (
                cached is not None
                and timeline_id
                and cached[0] == project_id
                and cached[1] == timeline_id
                and cached[2] == current_tc
                and (now - cached[3]) < MARKER_REFRESH_INTERVAL_SEC
            ):
                return cached[4]

            current_tc, offset, start_frame, fps_int, use_df = self._session.current_offset(
                project,
                timeline,
                current_tc=current_tc,
                project_id=project_id,
                timeline_id=timeline_id,
            )
            if offset is None or start_frame is None:
                self._invalidate_poll_cache()
                return PollResult(status="no_marker", hint="无法解析当前帧时间码")
            markers = timeline.GetMarkers() or {}
        except Exception:
            self._session.reset()
            self._invalidate_poll_cache()
            return PollResult(status="disconnected", hint="未连接到 DaVinci Resolve")

        raw_key, info = find_marker(markers, offset)
        if info is None:
            res = PollResult(status="no_marker", hint="当前帧无 Timeline Marker")
            if timeline_id and current_tc:
                self._poll_cache = (project_id, timeline_id, current_tc, now, res)
            return res

        frame_id = normalize_frame_key(raw_key)
        name = str(info.get("name") or "")
        note = str(info.get("note") or "")
        identity = MarkerIdentity(
            project_id=project_id,
            project_name=safe_str(project, "GetName"),
            timeline_id=timeline_id,
            timeline_name=safe_str(timeline, "GetName"),
            frame_id=frame_id,
            timecode=current_tc or frame_to_tc(start_frame + frame_id, fps_int, use_df),
            color=str(info.get("color") or "Blue"),
            duration=max(1, int(round(float(info.get("duration") or 1)))),
            custom_data=str(info.get("customData") or ""),
            old_name=name,
            old_note=note,
        )
        res = PollResult(status="ok", marker=identity, name=name, markdown=note)
        if timeline_id and current_tc:
            self._poll_cache = (project_id, timeline_id, current_tc, now, res)
        return res

    def locate_marker(self, draft: dict[str, Any]) -> LocateResult:
        self._invalidate_poll_cache()
        project_name = str(draft.get("project_name") or "")
        resolve, project, target_tl, status, err = self._session.resolve_draft_timeline(draft)
        if status:
            return LocateResult(status=status, project_name=project_name, message=err)

        try:
            cur_tl = project.GetCurrentTimeline()
            cur_tl_id = safe_str(cur_tl, "GetUniqueId") if cur_tl is not None else ""
            target_tl_id = safe_str(target_tl, "GetUniqueId")
            if cur_tl is None or (target_tl_id and cur_tl_id != target_tl_id):
                if not project.SetCurrentTimeline(target_tl):
                    return LocateResult(status="error", project_name=project_name, message="切换原时间线失败")
            if safe_str(resolve, "GetCurrentPage") in ("media", ""):
                resolve.OpenPage("edit")
            timecode = str(draft.get("timecode") or "")
            if not timecode:
                fps_int, is_df = timeline_fps(project, target_tl)
                timecode = frame_to_tc(int(target_tl.GetStartFrame()) + int(draft["frame_id"]), fps_int, is_df)
            if not target_tl.SetCurrentTimecode(timecode):
                return LocateResult(status="error", project_name=project_name, message="移动播放头失败")
        except Exception as exc:
            self._session.reset()
            return LocateResult(status="disconnected", project_name=project_name, message=f"DaVinci 通信失败：{exc}")

        return LocateResult(status="located", project_name=project_name)

    def check_draft_position(self, draft: dict[str, Any]) -> str:
        resolve, project, timeline, _err = self._session.get_project_and_timeline()
        if resolve is None:
            return "disconnected"
        if project is None or not project_matches(
            project, str(draft.get("project_id") or ""), str(draft.get("project_name") or "")
        ):
            return "mismatch"
        if timeline is None:
            return "moved"
        timeline_id = str(draft.get("timeline_id") or "")
        timeline_name = str(draft.get("timeline_name") or "")
        cur_tl_id = safe_str(timeline, "GetUniqueId")
        cur_tl_name = safe_str(timeline, "GetName")
        if timeline_id and cur_tl_id:
            if cur_tl_id != timeline_id:
                return "moved"
        elif timeline_name and cur_tl_name != timeline_name:
            return "moved"
        try:
            current_tc = timeline.GetCurrentTimecode()
            if not current_tc:
                return "moved"
            target_tc = str(draft.get("timecode") or "")
            if target_tc and current_tc == target_tc:
                return "at_target"
            _tc, offset, _sf, _fps, _df = self._session.current_offset(
                project,
                timeline,
                current_tc=current_tc,
                project_id=safe_str(project, "GetUniqueId"),
                timeline_id=cur_tl_id,
            )
            if offset is None:
                return "moved"
            return "at_target" if offset == normalize_frame_key(draft["frame_id"]) else "moved"
        except Exception:
            self._session.reset()
            return "disconnected"

    def save_marker(
        self,
        draft: dict[str, Any],
        name: str,
        markdown: str,
        require_at_position: bool = False,
    ) -> SaveResult:
        self._invalidate_poll_cache()
        if require_at_position:
            pos = self.check_draft_position(draft)
            if pos == "disconnected":
                return SaveResult(ok=False, reason="disconnected", error="未连接到 DaVinci Resolve")
            if pos == "mismatch":
                project_name = str(draft.get("project_name") or "")
                return SaveResult(ok=False, reason="mismatch", error=f"当前项目不匹配，请先在 DaVinci 打开《{project_name}》")
            if pos != "at_target":
                return SaveResult(ok=False, reason="not_located", error="播放头已离开原位置，请重新定位")

        _resolve, _project, target_tl, status, err = self._session.resolve_draft_timeline(draft)
        if status:
            return SaveResult(ok=False, reason=status, error=err)

        frame_id = normalize_frame_key(draft["frame_id"])
        color = str(draft.get("color") or "Blue")
        duration = max(1, int(round(float(draft.get("duration") or 1))))
        custom_data = str(draft.get("custom_data") or "")
        old_name = str(draft.get("old_name") or "")
        old_note = str(draft.get("old_note") or "")
        clean_md = norm_lf(markdown)

        try:
            markers = target_tl.GetMarkers() or {}
            raw_key, existing = find_marker(markers, frame_id)
            had_existing = existing is not None
            target_frame = frame_id
            if existing is not None:
                color = str(existing.get("color") or color)
                duration = max(1, int(round(float(existing.get("duration") or duration))))
                custom_data = str(existing.get("customData") or custom_data)
                old_name = str(existing.get("name") or old_name)
                old_note = str(existing.get("note") or old_note)
                if str(existing.get("name") or "") == name and norm_lf(str(existing.get("note") or "")) == clean_md:
                    return SaveResult(ok=True)
                target_frame = normalize_frame_key(raw_key)
                if not target_tl.DeleteMarkerAtFrame(target_frame):
                    return SaveResult(ok=False, reason="write_failed", error="删除旧 Marker 失败")

            if not add_marker(target_tl, target_frame, color, name, clean_md, duration, custom_data):
                if had_existing:
                    add_marker(target_tl, target_frame, color, old_name, old_note, duration, custom_data)
                return SaveResult(ok=False, reason="write_failed", error="写入 Marker 失败，已尝试恢复原内容")

            verified, verify_err, exists_now = verify_marker(
                target_tl, target_frame, name, clean_md, color, duration, custom_data
            )
            if not verified:
                if had_existing and not exists_now:
                    add_marker(target_tl, target_frame, color, old_name, old_note, duration, custom_data)
                return SaveResult(ok=False, reason="verify_failed", error=verify_err)
            return SaveResult(ok=True)
        except Exception as exc:
            self._session.reset()
            return SaveResult(ok=False, reason="disconnected", error=str(exc))
