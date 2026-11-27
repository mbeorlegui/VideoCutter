"""Domain validation and safe Windows filename generation."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .models import ClipSegment, ValidationIssue, format_filename_timestamp, format_timestamp

_INVALID_WIN_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RE = re.compile(r"\s+")
_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sanitize_filename(name: str, max_length: int = 80, fallback: str = "clip") -> str:
    """Sanitize arbitrary text into a clean Windows-safe filename stem."""
    cleaned = _INVALID_WIN_CHARS_RE.sub("", name)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip(" .")
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip(" .")
    if not cleaned or cleaned.upper() in _WINDOWS_RESERVED:
        return fallback
    return cleaned


def build_clip_filename(index: int, segment: ClipSegment, total_clips: int) -> str:
    """Build an ordered filename for a clip, using the coach's title if provided."""
    width = max(2, len(str(max(1, total_clips))))
    prefix = f"{index:0{width}d}"
    if segment.title.strip():
        stem = sanitize_filename(segment.title, fallback=f"clip_{prefix}")
    else:
        start_tag = format_filename_timestamp(segment.start_seconds)
        end_tag = format_filename_timestamp(segment.end_seconds)
        stem = f"{start_tag}-{end_tag}"
    return f"{prefix} - {stem}.mp4"


def build_unique_clip_filenames(segments: list[ClipSegment]) -> list[str]:
    """Build ordered, collision-free filenames for all clips."""
    total = len(segments)
    seen: dict[str, int] = {}
    filenames: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        candidate = build_clip_filename(idx, seg, total)
        key = candidate.lower()
        if key not in seen:
            seen[key] = 1
            filenames.append(candidate)
        else:
            seen[key] += 1
            stem = candidate[:-4]
            filenames.append(f"{stem} ({seen[key]}).mp4")
    return filenames


def validate_segments_against_duration(
    segments: list[ClipSegment],
    duration_seconds: float,
    tolerance_seconds: float = 0.5,
) -> list[ValidationIssue]:
    """Verify every segment lies within the source video duration."""
    issues: list[ValidationIssue] = []
    if duration_seconds <= 0:
        return issues

    formatted_duration = format_timestamp(duration_seconds)
    for row_idx, seg in enumerate(segments):
        if seg.start_seconds >= duration_seconds or seg.end_seconds > duration_seconds + tolerance_seconds:
            issues.append(
                ValidationIssue(
                    row_index=row_idx,
                    code="ERR_EXCEEDS_DURATION",
                    params={"duration": formatted_duration},
                )
            )
    return issues


def validate_url(url: str) -> bool:
    """Basic syntactic validation for http/https video links."""
    stripped = url.strip()
    if not stripped:
        return False
    parsed = urlparse(stripped)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)
