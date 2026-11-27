"""Pure domain models, timestamp parsing, and validation rules."""

from .models import (
    ClipSegment,
    ExportMode,
    ExportOptions,
    HistoryEntry,
    JobProgress,
    JobResult,
    ParsedLine,
    SourceType,
    ValidationIssue,
    VideoMetadata,
    VideoSource,
    format_timestamp,
)
from .timestamp_parser import (
    parse_single_timestamp,
    parse_timestamps_file,
    parse_timestamps_text,
    segments_to_text,
)
from .validators import (
    build_clip_filename,
    build_unique_clip_filenames,
    sanitize_filename,
    validate_segments_against_duration,
    validate_url,
)

__all__ = [
    "ClipSegment",
    "ExportMode",
    "ExportOptions",
    "HistoryEntry",
    "JobProgress",
    "JobResult",
    "ParsedLine",
    "SourceType",
    "ValidationIssue",
    "VideoMetadata",
    "VideoSource",
    "build_clip_filename",
    "build_unique_clip_filenames",
    "format_timestamp",
    "parse_single_timestamp",
    "parse_timestamps_file",
    "parse_timestamps_text",
    "sanitize_filename",
    "segments_to_text",
    "validate_segments_against_duration",
    "validate_url",
]
