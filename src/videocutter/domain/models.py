"""Core domain data models for VideoCutter."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class SourceType(str, Enum):
    LOCAL = "local"
    URL = "url"


class ExportMode(str, Enum):
    CONCAT = "concat"
    SEPARATE = "separate"


def format_timestamp(seconds: float) -> str:
    """Format seconds into MM:SS or H:MM:SS (preserving fractional tenths if non-zero)."""
    if seconds < 0:
        seconds = 0.0
    total_ms = round(seconds * 1000)
    ms = total_ms % 1000
    total_sec = total_ms // 1000
    hours = total_sec // 3600
    minutes = (total_sec % 3600) // 60
    secs = total_sec % 60

    if hours > 0:
        base = f"{hours}:{minutes:02d}:{secs:02d}"
    else:
        base = f"{minutes:02d}:{secs:02d}"

    if ms > 0:
        frac = f"{ms:03d}".rstrip("0")
        return f"{base}.{frac}"
    return base


def format_filename_timestamp(seconds: float) -> str:
    """Filesystem-safe timestamp formatting, e.g. 12m30s or 1h05m10s."""
    total_sec = round(max(0.0, seconds))
    hours = total_sec // 3600
    minutes = (total_sec % 3600) // 60
    secs = total_sec % 60
    if hours > 0:
        return f"{hours}h{minutes:02d}m{secs:02d}s"
    return f"{minutes:02d}m{secs:02d}s"


@dataclass(frozen=True)
class VideoSource:
    source_type: SourceType
    value: str
    download_resolution: int = 720  # 0 means best available
    keep_downloaded_source: bool = False


@dataclass(frozen=True)
class ClipSegment:
    start_seconds: float
    end_seconds: float
    title: str = ""
    raw_line: str = ""

    @property
    def duration_seconds(self) -> float:
        return max(0.0, self.end_seconds - self.start_seconds)

    @property
    def start_formatted(self) -> str:
        return format_timestamp(self.start_seconds)

    @property
    def end_formatted(self) -> str:
        return format_timestamp(self.end_seconds)

    @property
    def duration_formatted(self) -> str:
        return format_timestamp(self.duration_seconds)


@dataclass(frozen=True)
class ParsedLine:
    line_number: int
    raw_text: str
    segment: ClipSegment | None = None
    error_code: str | None = None
    error_params: dict[str, Any] = field(default_factory=dict)

    @property
    def is_valid(self) -> bool:
        return self.segment is not None and self.error_code is None


@dataclass(frozen=True)
class ValidationIssue:
    row_index: int | None
    code: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExportOptions:
    mode: ExportMode
    output_dir: Path
    output_name: str = ""
    show_title_overlay: bool = False
    overlay_duration_seconds: float = 3.0


@dataclass(frozen=True)
class VideoMetadata:
    duration_seconds: float
    width: int
    height: int
    fps: float
    has_audio: bool
    title: str = ""


@dataclass
class HistoryEntry:
    id: str
    name: str
    source_type: SourceType
    source_value: str
    raw_text: str
    segments: list[ClipSegment]
    export_mode: ExportMode
    show_title_overlay: bool
    download_resolution: int
    keep_downloaded_source: bool
    output_dir: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class JobProgress:
    stage: str  # downloading | probing | cutting | concatenating | done
    percent: float
    current_clip: int = 0
    total_clips: int = 0
    detail: str = ""


@dataclass(frozen=True)
class JobResult:
    output_files: list[Path]
    output_dir: Path
    clips_count: int
    total_duration_seconds: float
    downloaded_source_path: Path | None = None
