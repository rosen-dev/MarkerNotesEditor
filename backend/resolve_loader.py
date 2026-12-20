from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

from backend.timecode import normalize_frame_key, parse_frame_rate


def load_dvr_module() -> Any | None:
    try:
        import DaVinciResolveScript as dvr_script

        return dvr_script
    except ImportError:
        pass

    candidates: list[Path] = []
    if api_dir := os.getenv("RESOLVE_SCRIPT_API"):
        candidates.append(Path(api_dir) / "Modules" / "DaVinciResolveScript.py")
    if sys.platform.startswith("win") or sys.platform.startswith("cygwin"):
        if program_data := os.getenv("PROGRAMDATA"):
            candidates.append(
                Path(program_data)
                / "Blackmagic Design"
                / "DaVinci Resolve"
                / "Support"
                / "Developer"
                / "Scripting"
                / "Modules"
                / "DaVinciResolveScript.py"
            )
    elif sys.platform.startswith("darwin"):
        candidates.append(
            Path("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules/DaVinciResolveScript.py")
        )
    else:
        candidates.append(Path("/opt/resolve/Developer/Scripting/Modules/DaVinciResolveScript.py"))

    for path in candidates:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("DaVinciResolveScript", str(path))
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            sys.modules["DaVinciResolveScript"] = module
            spec.loader.exec_module(module)
            return sys.modules.get("DaVinciResolveScript", module)
        except Exception:
            continue
    return None


def safe_str(obj: Any, method: str, default: str = "") -> str:
    fn = getattr(obj, method, None)
    if not callable(fn):
        return default
    try:
        val = fn()
        return str(val) if val is not None else default
    except Exception:
        return default


def norm_lf(text: str) -> str:
    return (text or "").replace("\r\n", "\n")


def timeline_fps(project: Any, timeline: Any) -> tuple[int, bool]:
    raw_rate = None
    drop_flag = None
    try:
        raw_rate = timeline.GetSetting("timelineFrameRate")
    except Exception:
        raw_rate = None
    if not raw_rate:
        try:
            raw_rate = project.GetSetting("timelineFrameRate")
        except Exception:
            raw_rate = None
    try:
        drop_flag = timeline.GetSetting("timelineDropFrameTimecode")
    except Exception:
        drop_flag = None
    if drop_flag in (None, ""):
        try:
            drop_flag = project.GetSetting("timelineDropFrameTimecode")
        except Exception:
            drop_flag = None
    return parse_frame_rate(raw_rate, drop_flag)


def find_marker(markers: dict[Any, Any], frame_id: int) -> tuple[Any, dict[str, Any]] | tuple[None, None]:
    for key, info in markers.items():
        try:
            if normalize_frame_key(key) == frame_id and isinstance(info, dict):
                return key, info
        except Exception:
            continue
    return None, None


def add_marker(
    timeline: Any,
    frame_id: int,
    color: str,
    name: str,
    note: str,
    duration: int,
    custom_data: str,
) -> bool:
    dur = max(1, int(duration))
    col = color or "Blue"
    clean_note = norm_lf(note)
    if custom_data:
        return bool(timeline.AddMarker(frame_id, col, name, clean_note, dur, custom_data))
    return bool(timeline.AddMarker(frame_id, col, name, clean_note, dur))


def verify_marker(
    timeline: Any,
    frame_id: int,
    expected_name: str,
    expected_note: str,
    expected_color: str,
    expected_duration: int,
    expected_custom_data: str,
) -> tuple[bool, str, bool]:
    markers = timeline.GetMarkers() or {}
    _raw_key, info = find_marker(markers, frame_id)
    if info is None:
        return False, "写入后回读失败：目标帧未找到 Marker", False

    actual_name = str(info.get("name") or "")
    actual_note = norm_lf(str(info.get("note") or ""))
    actual_color = str(info.get("color") or "")
    actual_duration = max(1, int(round(float(info.get("duration") or 1))))
    actual_custom = str(info.get("customData") or "")

    exp_color = expected_color or "Blue"
    exp_duration = max(1, int(expected_duration))
    exp_note = norm_lf(expected_note)
    exp_custom = expected_custom_data or ""

    mismatches: list[str] = []
    if actual_name != expected_name:
        mismatches.append("name")
    if actual_note != exp_note:
        mismatches.append("note")
    if actual_color != exp_color:
        mismatches.append("color")
    if actual_duration != exp_duration:
        mismatches.append("duration")
    if actual_custom != exp_custom:
        mismatches.append("customData")

    if mismatches:
        return False, "写入后回读校验不一致：" + ", ".join(mismatches), True
    return True, "", True


def project_matches(project: Any, project_id: str, project_name: str) -> bool:
    cur_id = safe_str(project, "GetUniqueId")
    cur_name = safe_str(project, "GetName")
    if project_id and cur_id:
        return cur_id == project_id
    return bool(project_name) and cur_name == project_name


def find_timeline(project: Any, timeline_id: str, timeline_name: str) -> Any | None:
    try:
        count = int(project.GetTimelineCount() or 0)
    except Exception:
        return None
    name_match = None
    for idx in range(1, count + 1):
        try:
            tl = project.GetTimelineByIndex(idx)
        except Exception:
            continue
        if tl is None:
            continue
        cur_id = safe_str(tl, "GetUniqueId")
        cur_name = safe_str(tl, "GetName")
        if timeline_id and cur_id == timeline_id:
            return tl
        if timeline_name and cur_name == timeline_name and name_match is None:
            name_match = tl
    return name_match
