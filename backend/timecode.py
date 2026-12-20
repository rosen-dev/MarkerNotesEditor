from __future__ import annotations

import math
import re

TC_RE = re.compile(r"^(\d+):(\d{2}):(\d{2})([:;])(\d{2})$")


def parse_frame_rate(raw_rate: str | float | int | None, drop_flag: str | bool | None = None) -> tuple[int, bool]:
    text = str(raw_rate or "").strip()
    is_df = "DF" in text.upper() or str(drop_flag or "").strip() in {"1", "true", "True"}
    cleaned = text.upper().replace("DF", "").replace("NDF", "").strip()
    try:
        fps_float = float(cleaned)
    except ValueError:
        fps_float = 24.0
    fps_int = max(1, int(round(fps_float)))
    if fps_int not in (30, 60):
        is_df = False
    return fps_int, is_df


def drop_frames_per_minute(fps_int: int) -> int:
    if fps_int == 30:
        return 2
    if fps_int == 60:
        return 4
    return int(round(fps_int * 0.066666))


def tc_to_frame(timecode: str, fps_int: int, drop_frame: bool) -> int | None:
    match = TC_RE.match((timecode or "").strip())
    if not match:
        return None
    hh, mm, ss, sep, ff = (
        int(match.group(1)),
        int(match.group(2)),
        int(match.group(3)),
        match.group(4),
        int(match.group(5)),
    )
    use_df = (drop_frame or sep == ";") and fps_int in (30, 60)
    total_minutes = hh * 60 + mm
    if use_df:
        drop = drop_frames_per_minute(fps_int)
        dropped = drop * (total_minutes - total_minutes // 10)
        return (total_minutes * 60 + ss) * fps_int + ff - dropped
    return (total_minutes * 60 + ss) * fps_int + ff


def frame_to_tc(abs_frame: int, fps_int: int, drop_frame: bool) -> str:
    frame = max(0, int(round(abs_frame)))
    use_df = drop_frame and fps_int in (30, 60)
    if use_df:
        drop = drop_frames_per_minute(fps_int)
        frames_per_10_min = fps_int * 600 - drop * 9
        frames_per_min = fps_int * 60 - drop
        d = frame // frames_per_10_min
        m = frame % frames_per_10_min
        if m >= drop:
            frame += drop * 9 * d + drop * ((m - drop) // frames_per_min)
        else:
            frame += drop * 9 * d
        sep = ";"
    else:
        sep = ":"
    ff = frame % fps_int
    total_seconds = frame // fps_int
    ss = total_seconds % 60
    total_minutes = total_seconds // 60
    mm = total_minutes % 60
    hh = total_minutes // 60
    return f"{hh:02d}:{mm:02d}:{ss:02d}{sep}{ff:02d}"


def normalize_frame_key(key: object) -> int:
    if isinstance(key, int):
        return key
    if isinstance(key, float) and math.isfinite(key):
        return int(round(key))
    return int(round(float(str(key))))
