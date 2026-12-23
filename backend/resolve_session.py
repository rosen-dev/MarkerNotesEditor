from __future__ import annotations

import time
from typing import Any

from backend.resolve_loader import find_timeline, load_dvr_module, project_matches, safe_str, timeline_fps
from backend.timecode import tc_to_frame

TIMELINE_META_TTL_SEC = 5.0


class ResolveSession:
    def __init__(self) -> None:
        self._dvr = None
        self.resolve: Any | None = None
        self._tl_meta_cache: tuple[str, str, float, int, bool, int | None] | None = None

    def reset(self) -> None:
        self.resolve = None
        self._tl_meta_cache = None

    def _get_resolve_and_pm(self) -> tuple[Any | None, Any | None]:
        if self.resolve is not None:
            try:
                pm = self.resolve.GetProjectManager()
                if pm is not None:
                    return self.resolve, pm
            except Exception:
                self.resolve = None
                self._tl_meta_cache = None
        if self._dvr is None:
            self._dvr = load_dvr_module()
        if self._dvr is None:
            return None, None
        try:
            self.resolve = self._dvr.scriptapp("Resolve")
            if self.resolve is None:
                return None, None
            pm = self.resolve.GetProjectManager()
            return self.resolve, pm
        except Exception:
            self.resolve = None
            self._tl_meta_cache = None
            return None, None

    def get_resolve(self) -> Any | None:
        resolve, _pm = self._get_resolve_and_pm()
        return resolve

    def get_project_and_timeline(self) -> tuple[Any | None, Any | None, Any | None, str]:
        resolve, pm = self._get_resolve_and_pm()
        if resolve is None:
            return None, None, None, "未连接到 DaVinci Resolve"
        try:
            project = pm.GetCurrentProject() if pm is not None else None
        except Exception:
            self.reset()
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

    def _timeline_meta(
        self,
        project: Any,
        timeline: Any,
        project_id: str,
        timeline_id: str,
        use_df_hint: bool,
    ) -> tuple[int, bool, int | None]:
        now = time.monotonic()
        cached = self._tl_meta_cache
        if (
            cached is not None
            and timeline_id
            and cached[0] == project_id
            and cached[1] == timeline_id
            and (now - cached[2]) < TIMELINE_META_TTL_SEC
            and cached[5] is not None
        ):
            return cached[3], cached[4], cached[5]
        fps_int, is_df = timeline_fps(project, timeline)
        use_df = is_df or use_df_hint
        start_raw = timeline.GetStartFrame()
        start_frame = int(start_raw) if start_raw is not None else tc_to_frame(
            safe_str(timeline, "GetStartTimecode"), fps_int, use_df
        )
        if timeline_id and start_frame is not None:
            self._tl_meta_cache = (project_id, timeline_id, now, fps_int, is_df, start_frame)
        return fps_int, is_df, start_frame

    def current_offset(
        self,
        project: Any,
        timeline: Any,
        current_tc: str | None = None,
        project_id: str = "",
        timeline_id: str = "",
    ) -> tuple[str | None, int | None, int | None, int, bool]:
        tc = current_tc if current_tc is not None else timeline.GetCurrentTimecode()
        if not tc:
            return None, None, None, 24, False
        fps_int, is_df, start_frame = self._timeline_meta(
            project, timeline, project_id, timeline_id, ";" in tc
        )
        use_df = is_df or (";" in tc)
        cur_frame = tc_to_frame(tc, fps_int, use_df)
        if cur_frame is None or start_frame is None:
            return tc, None, start_frame, fps_int, use_df
        return tc, cur_frame - start_frame, start_frame, fps_int, use_df
