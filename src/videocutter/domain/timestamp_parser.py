"""Flexible parser for match moment timestamp ranges and optional titles."""

from __future__ import annotations

import re
from pathlib import Path

from .models import ClipSegment, ParsedLine, format_timestamp

# Matches MM:SS(.fff) or HH:MM:SS(.fff), also tolerating decimal comma.
_TS_TOKEN = r"(?P<{name}>\d{{1,3}}:\d{{2}}(?::\d{{2}})?(?:[.,]\d{{1,3}})?)"

# Optional leading list bullet or numbering like "1) ", "1. ", "- ", "• "
_LEADING_MARKER_RE = re.compile(r"^\s*(?:(?:\d+[.)]\s+)|(?:[-*•]\s+))")

# Full range line: <start> <sep> <end> <optional title>
_RANGE_RE = re.compile(
    rf"^{_TS_TOKEN.format(name='start')}"
    r"(?:\s*(?:->|[-–—])\s*|\s+(?:a|al|to)\s+)"
    rf"{_TS_TOKEN.format(name='end')}"
    r"(?P<rest>.*)$",
    re.IGNORECASE,
)

# Detect a line starting with a single timestamp (so we give a helpful error)
_SINGLE_TS_RE = re.compile(rf"^{_TS_TOKEN.format(name='start')}(?:\s+.*)?$")

# Strip leading separator punctuation before the optional title
_TITLE_PREFIX_RE = re.compile(r"^[\s\-–—:|;,]+")


class TimestampParseError(ValueError):
    """Structured error raised when parsing a single timestamp string."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


def parse_single_timestamp(token: str) -> float:
    """Parse MM:SS(.ms) or HH:MM:SS(.ms) into seconds.

    In 2-part MM:SS notation, minutes >= 60 are allowed (e.g., 92:15 in football).
    In 3-part HH:MM:SS notation, both minutes and seconds must be < 60.
    """
    cleaned = token.strip().replace(",", ".")
    parts = cleaned.split(":")
    if len(parts) not in (2, 3):
        raise TimestampParseError("ERR_INVALID_FORMAT")

    try:
        if len(parts) == 2:
            minutes = int(parts[0])
            seconds = float(parts[1])
            if minutes < 0 or seconds < 0 or seconds >= 60:
                raise TimestampParseError("ERR_INVALID_TIME_COMPONENT")
            return round(minutes * 60 + seconds, 3)

        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = float(parts[2])
        if hours < 0 or minutes < 0 or minutes >= 60 or seconds < 0 or seconds >= 60:
            raise TimestampParseError("ERR_INVALID_TIME_COMPONENT")
        return round(hours * 3600 + minutes * 60 + seconds, 3)
    except TimestampParseError:
        raise
    except ValueError as exc:
        raise TimestampParseError("ERR_INVALID_FORMAT") from exc


def parse_timestamp_line(raw_line: str, line_number: int = 1) -> ParsedLine:
    """Parse a single non-empty line into a ParsedLine with segment or error."""
    stripped = raw_line.strip()
    candidate = _LEADING_MARKER_RE.sub("", stripped)

    match = _RANGE_RE.match(candidate)
    if not match:
        if _SINGLE_TS_RE.match(candidate):
            return ParsedLine(
                line_number=line_number,
                raw_text=stripped,
                error_code="ERR_SINGLE_TIMESTAMP",
            )
        return ParsedLine(
            line_number=line_number,
            raw_text=stripped,
            error_code="ERR_INVALID_FORMAT",
        )

    start_token = match.group("start")
    end_token = match.group("end")
    rest = match.group("rest") or ""

    # If rest immediately starts with alphanumeric (e.g. "12:30 - 12:45abc"), invalid
    if rest and not re.match(r"^[\s\-–—:|;,]", rest):
        return ParsedLine(
            line_number=line_number,
            raw_text=stripped,
            error_code="ERR_INVALID_FORMAT",
        )

    try:
        start_sec = parse_single_timestamp(start_token)
        end_sec = parse_single_timestamp(end_token)
    except TimestampParseError as exc:
        return ParsedLine(
            line_number=line_number,
            raw_text=stripped,
            error_code=exc.code,
        )

    if end_sec <= start_sec:
        return ParsedLine(
            line_number=line_number,
            raw_text=stripped,
            error_code="ERR_END_BEFORE_START",
        )

    title = _TITLE_PREFIX_RE.sub("", rest).strip()
    segment = ClipSegment(
        start_seconds=start_sec,
        end_seconds=end_sec,
        title=title,
        raw_line=stripped,
    )
    return ParsedLine(line_number=line_number, raw_text=stripped, segment=segment)


def parse_timestamps_text(text: str) -> list[ParsedLine]:
    """Parse multiline text preserving exact input order.

    Blank lines and comment lines (# or //) are ignored.
    """
    results: list[ParsedLine] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue
        results.append(parse_timestamp_line(stripped, line_number=idx))
    return results


def parse_timestamps_file(path: Path) -> list[ParsedLine]:
    """Read a UTF-8 (or fallback latin-1) text file and parse timestamp lines."""
    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        content = path.read_text(encoding="latin-1")
    return parse_timestamps_text(content)


def segments_to_text(segments: list[ClipSegment]) -> str:
    """Serialize valid segments back to canonical plain-text lines."""
    lines: list[str] = []
    for seg in segments:
        base = f"{format_timestamp(seg.start_seconds)} - {format_timestamp(seg.end_seconds)}"
        if seg.title:
            lines.append(f"{base} {seg.title}")
        else:
            lines.append(base)
    return "\n".join(lines)
