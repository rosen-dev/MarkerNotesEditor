from __future__ import annotations

from typing import Any

from backend.models import LocateResult, MarkerIdentity, PollResult, SaveResult
from backend.resolve_loader import (
    add_marker,
    find_marker,
    find_timeline,
    load_dvr_module,
    norm_lf,
    project_matches,
    safe_str,
    timeline_fps,
    verify_marker,
)
from backend.timecode import frame_to_tc, normalize_frame_key, tc_to_frame


class ResolveClient:
    def __init__(self) -> None:
        self._dvr = None
        self._resolve = None

    def _get_resolve(self) -> Any | None:
        if self._resolve is not None:
            try:
                if self._resolve.GetProjectManager() is not None:
                    return self._resolve
            except Exception:
                self._resolve = None
        if self._dvr is None:
            self._dvr = load_dvr_module()
        if self._dvr is None:
            return None
        try:
            self._resolve = self._dvr.scriptapp("Resolve")
        except Exception:
            self._resolve = None
        return self._resolve

    def _get_project_and_timeline(self) -> tuple[Any | None, Any | None, Any | None, str]:
        resolve = self._get_resolve()
        if resolve is None:
            return None, None, None, "未连接到 DaVinci Resolve"
        try:
            pm = resolve.GetProjectManager()
            project = pm.GetCurrentProject() if pm is not None else None
        except Exception:
            self._resolve = None
            return None, None, None, "未连接到 DaVinci Resolve"
        if project is None:
            return resolve, None, None, "当前无打开的项目"
        try:
            timeline = project.GetCurrentTimeline()
        except Exception:
            return resolve, project, None, "当前无打开的时间线"
        if timeline is None:
            return resolve, project, None, "当前无打开的时间线"
        return resolve, project, timeline, ""

    def poll_current_marker(self) -> PollResult:
        resolve, project, timeline, err = self._get_project_and_timeline()
        if resolve is None:
            return PollResult(status="disconnected", hint=err)
        if project is None:
            return PollResult(status="no_project", hint=err)
        if timeline is None:
            return PollResult(status="no_timeline", hint=err)

        try:
            current_tc = timeline.GetCurrentTimecode()
            if not current_tc:
                return PollResult(status="no_marker", hint="当前页面无可用播放头")
            fps_int, is_df = timeline_fps(project, timeline)
            use_df = is_df or (";" in current_tc)
            cur_frame = tc_to_frame(current_tc, fps_int, use_df)
            start_frame_raw = timeline.GetStartFrame()
            start_frame = int(start_frame_raw) if start_frame_raw is not None else tc_to_frame(
                safe_str(timeline, "GetStartTimecode"), fps_int, use_df
            )
            if cur_frame is None or start_frame is None:
                return PollResult(status="no_marker", hint="无法解析当前帧时间码")
            offset = cur_frame - start_frame
            markers = timeline.GetMarkers() or {}
        except Exception:
            self._resolve = None
            return PollResult(status="disconnected", hint="未连接到 DaVinci Resolve")

        raw_key, info = find_marker(markers, offset)
        if info is None:
            return PollResult(status="no_marker", hint="当前帧无 Timeline Marker")

        frame_id = normalize_frame_key(raw_key)
        tc_text = current_tc or frame_to_tc(start_frame + frame_id, fps_int, use_df)
        name = str(info.get("name") or "")
        note = str(info.get("note") or "")
        color = str(info.get("color") or "Blue")
        duration = max(1, int(round(float(info.get("duration") or 1))))
        custom_data = str(info.get("customData") or "")
        identity = MarkerIdentity(
            project_id=safe_str(project, "GetUniqueId"),
            project_name=safe_str(project, "GetName"),
            timeline_id=safe_str(timeline, "GetUniqueId"),
            timeline_name=safe_str(timeline, "GetName"),
            frame_id=frame_id,
            timecode=tc_text,
            color=color,
            duration=duration,
            custom_data=custom_data,
            old_name=name,
            old_note=note,
        )
        return PollResult(status="ok", marker=identity, name=name, markdown=note)

    def locate_marker(self, draft: dict[str, Any]) -> LocateResult:
        resolve, project, _timeline, err = self._get_project_and_timeline()
        if resolve is None:
            return LocateResult(status="disconnected", message=err)
        project_id = str(draft.get("project_id") or "")
        project_name = str(draft.get("project_name") or "")
        if project is None or not project_matches(project, project_id, project_name):
            return LocateResult(
                status="mismatch",
                project_name=project_name,
                message=f"当前项目不匹配，请先在 DaVinci 打开《{project_name}》",
            )

        timeline_id = str(draft.get("timeline_id") or "")
        timeline_name = str(draft.get("timeline_name") or "")
        target_tl = find_timeline(project, timeline_id, timeline_name)
        if target_tl is None:
            return LocateResult(
                status="timeline_missing",
                project_name=project_name,
                message=f"未找到原时间线《{timeline_name}》",
            )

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
            self._resolve = None
            return LocateResult(status="disconnected", project_name=project_name, message=f"DaVinci 通信失败：{exc}")

        return LocateResult(status="located", project_name=project_name)

    def check_draft_position(self, draft: dict[str, Any]) -> str:
        resolve, project, timeline, _err = self._get_project_and_timeline()
        if resolve is None:
            return "disconnected"
        project_id = str(draft.get("project_id") or "")
        project_name = str(draft.get("project_name") or "")
        if project is None or not project_matches(project, project_id, project_name):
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
            fps_int, is_df = timeline_fps(project, timeline)
            use_df = is_df or (";" in current_tc)
            cur_frame = tc_to_frame(current_tc, fps_int, use_df)
            start_frame_raw = timeline.GetStartFrame()
            start_frame = int(start_frame_raw) if start_frame_raw is not None else tc_to_frame(
                safe_str(timeline, "GetStartTimecode"), fps_int, use_df
            )
            if cur_frame is None or start_frame is None:
                return "moved"
            target_frame = normalize_frame_key(draft["frame_id"])
            return "at_target" if (cur_frame - start_frame) == target_frame else "moved"
        except Exception:
            self._resolve = None
            return "disconnected"

    def save_marker(
        self,
        draft: dict[str, Any],
        name: str,
        markdown: str,
        require_at_position: bool = False,
    ) -> SaveResult:
        if require_at_position:
            pos = self.check_draft_position(draft)
            if pos == "disconnected":
                return SaveResult(ok=False, reason="disconnected", error="未连接到 DaVinci Resolve")
            if pos == "mismatch":
                project_name = str(draft.get("project_name") or "")
                return SaveResult(ok=False, reason="mismatch", error=f"当前项目不匹配，请先在 DaVinci 打开《{project_name}》")
            if pos != "at_target":
                return SaveResult(ok=False, reason="not_located", error="播放头已离开原位置，请重新定位")

        resolve, project, _timeline, err = self._get_project_and_timeline()
        if resolve is None:
            return SaveResult(ok=False, reason="disconnected", error=err)
        project_id = str(draft.get("project_id") or "")
        project_name = str(draft.get("project_name") or "")
        if project is None or not project_matches(project, project_id, project_name):
            return SaveResult(ok=False, reason="mismatch", error=f"当前项目不匹配，请先在 DaVinci 打开《{project_name}》")

        timeline_id = str(draft.get("timeline_id") or "")
        timeline_name = str(draft.get("timeline_name") or "")
        target_tl = find_timeline(project, timeline_id, timeline_name)
        if target_tl is None:
            return SaveResult(ok=False, reason="timeline_missing", error=f"未找到原时间线《{timeline_name}》")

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
            self._resolve = None
            return SaveResult(ok=False, reason="disconnected", error=str(exc))
