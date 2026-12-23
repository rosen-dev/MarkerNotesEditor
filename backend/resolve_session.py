from __future__ import annotations

from typing import Any

from backend.resolve_loader import find_timeline, load_dvr_module, project_matches, safe_str, timeline_fps
from backend.timecode import tc_to_frame


class ResolveSession:
    def __init__(self) -> None:
        self._dvr = None
        self.resolve: Any | None = None

    def reset(self) -> None:
        self.resolve = None

    def get_resolve(self) -> Any | None:
        if self.resolve is not None:
            try:
                if self.resolve.GetProjectManager() is not None:
                    return self.resolve
            except Exception:
                self.resolve = None
        if self._dvr is None:
            self._dvr = load_dvr_module()
        if self._dvr is None:
            return None
        try:
            self.resolve = self._dvr.scriptapp("Resolve")
        except Exception:
            self.resolve = None
        return self.resolve

    def get_project_and_timeline(self) -> tuple[Any | None, Any | None, Any | None, str]:
        resolve = self.get_resolve()
        if resolve is None:
            return None, None, None, "未连接到 DaVinci Resolve"
        try:
            pm = resolve.GetProjectManager()
            project = pm.GetCurrentProject() if pm is not None else None
        except Exception:
            self.resolve = None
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

    def resolve_draft_timeline(
        self, draft: dict[str, Any]
    ) -> tuple[Any | None, Any | None, Any | None, str, str]:
        resolve, project, _timeline, err = self.get_project_and_timeline()
        if resolve is None:
            return None, None, None, "disconnected", err
        project_id = str(draft.get("project_id") or "")
        project_name = str(draft.get("project_name") or "")
        if project is None or not project_matches(project, project_id, project_name):
            return (
                resolve,
                None,
                None,
                "mismatch",
                f"当前项目不匹配，请先在 DaVinci 打开《{project_name}》",
            )
        timeline_id = str(draft.get("timeline_id") or "")
        timeline_name = str(draft.get("timeline_name") or "")
        target_tl = find_timeline(project, timeline_id, timeline_name)
        if target_tl is None:
            return resolve, project, None, "timeline_missing", f"未找到原时间线《{timeline_name}》"
        return resolve, project, target_tl, "", ""

    def current_offset(
        self, project: Any, timeline: Any
    ) -> tuple[str | None, int | None, int | None, int, bool]:
        current_tc = timeline.GetCurrentTimecode()
        if not current_tc:
            return None, None, None, 24, False
        fps_int, is_df = timeline_fps(project, timeline)
        use_df = is_df or (";" in current_tc)
        cur_frame = tc_to_frame(current_tc, fps_int, use_df)
        start_raw = timeline.GetStartFrame()
        start_frame = int(start_raw) if start_raw is not None else tc_to_frame(
            safe_str(timeline, "GetStartTimecode"), fps_int, use_df
        )
        if cur_frame is None or start_frame is None:
            return current_tc, None, start_frame, fps_int, use_df
        return current_tc, cur_frame - start_frame, start_frame, fps_int, use_df
