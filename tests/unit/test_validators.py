"""Unit tests for filename sanitization, ordering, and duration validation."""

from videocutter.domain.models import ClipSegment
from videocutter.domain.validators import (
    build_unique_clip_filenames,
    sanitize_filename,
    validate_segments_against_duration,
    validate_url,
)


def test_sanitize_filename_windows_safe():
    assert sanitize_filename('Salida: "derecha" / gol?') == "Salida derecha gol"
    assert sanitize_filename("CON") == "clip"
    assert sanitize_filename("   ...  ") == "clip"
    assert sanitize_filename("Presión   alta  ") == "Presión alta"


def test_build_unique_clip_filenames_preserves_order_and_titles():
    segments = [
        ClipSegment(750, 768, "Salida desde el fondo"),
        ClipSegment(1450, 1475, ""),
        ClipSegment(1800, 1820, "Salida desde el fondo"),
    ]
    names = build_unique_clip_filenames(segments)
    assert names == [
        "01 - Salida desde el fondo.mp4",
        "02 - 24m10s-24m35s.mp4",
        "03 - Salida desde el fondo.mp4",
    ]


def test_validate_segments_against_duration():
    segments = [
        ClipSegment(10, 20, "OK"),
        ClipSegment(95, 100.2, "Tolerance OK"),
        ClipSegment(95, 105, "Too long"),
        ClipSegment(120, 130, "Starts past end"),
    ]
    issues = validate_segments_against_duration(segments, duration_seconds=100.0)
    assert [i.row_index for i in issues] == [2, 3]
    assert all(i.code == "ERR_EXCEEDS_DURATION" for i in issues)


def test_validate_url():
    assert validate_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert validate_url("http://example.com/match.mp4")
    assert not validate_url("")
    assert not validate_url("C:/videos/match.mp4")
    assert not validate_url("ftp://example.com/match.mp4")
