"""Unit tests for timestamp parser and serialization."""

from pathlib import Path

import pytest

from videocutter.domain.models import ClipSegment, format_timestamp
from videocutter.domain.timestamp_parser import (
    TimestampParseError,
    parse_single_timestamp,
    parse_timestamps_file,
    parse_timestamps_text,
    segments_to_text,
)


def test_parse_single_timestamp_variants():
    assert parse_single_timestamp("00:30") == 30.0
    assert parse_single_timestamp("12:45") == 765.0
    assert parse_single_timestamp("92:15") == 5535.0  # football stoppage time in MM:SS
    assert parse_single_timestamp("1:05:10") == 3910.0
    assert parse_single_timestamp("01:05:10.5") == 3910.5
    assert parse_single_timestamp("01:05:10,25") == 3910.25


@pytest.mark.parametrize("bad", ["", "12", "12:60", "1:60:00", "1:10:65", "abc:de"])
def test_parse_single_timestamp_invalid(bad):
    with pytest.raises(TimestampParseError):
        parse_single_timestamp(bad)


def test_parse_multiline_preserves_order_and_titles():
    raw = """
    # Comentario de partido
    24:10 - 24:35 Error en marca
    1) 12:30-12:48 - Salida desde el fondo
    01:02:15 a 01:02:40 | Gol de contraataque
    - 05:00 to 05:20

    // Otro comentario
    45:10 – 45:25; Presión alta
    """
    parsed = parse_timestamps_text(raw)
    assert len(parsed) == 5
    assert all(p.is_valid for p in parsed)

    # Order is strictly preserved (NOT auto-sorted)
    assert parsed[0].segment == ClipSegment(1450.0, 1475.0, "Error en marca", "24:10 - 24:35 Error en marca")
    assert parsed[1].segment.start_seconds == 750.0
    assert parsed[1].segment.end_seconds == 768.0
    assert parsed[1].segment.title == "Salida desde el fondo"
    assert parsed[2].segment.start_seconds == 3735.0
    assert parsed[2].segment.end_seconds == 3760.0
    assert parsed[2].segment.title == "Gol de contraataque"
    assert parsed[3].segment.start_seconds == 300.0
    assert parsed[3].segment.end_seconds == 320.0
    assert parsed[3].segment.title == ""
    assert parsed[4].segment.title == "Presión alta"


def test_parse_errors_reported_per_line():
    raw = """
    12:30 Salida sin fin
    15:00 - 14:30 Fin menor que inicio
    10:70 - 11:00 Segundos invalidos
    texto cualquiera
    01:00 - 01:30 Valido
    """
    parsed = parse_timestamps_text(raw)
    assert len(parsed) == 5
    assert parsed[0].error_code == "ERR_SINGLE_TIMESTAMP"
    assert parsed[1].error_code == "ERR_END_BEFORE_START"
    assert parsed[2].error_code == "ERR_INVALID_TIME_COMPONENT"
    assert parsed[3].error_code == "ERR_INVALID_FORMAT"
    assert parsed[4].is_valid


def test_parse_file_with_utf8_and_latin1(tmp_path: Path):
    utf8_file = tmp_path / "moments_utf8.txt"
    utf8_file.write_text("00:10 - 00:25 Presión\n", encoding="utf-8-sig")
    parsed_utf8 = parse_timestamps_file(utf8_file)
    assert len(parsed_utf8) == 1
    assert parsed_utf8[0].segment.title == "Presión"

    latin1_file = tmp_path / "moments_latin1.txt"
    latin1_file.write_bytes("00:10 - 00:25 Transición rápida\n".encode("latin-1"))
    parsed_latin1 = parse_timestamps_file(latin1_file)
    assert len(parsed_latin1) == 1
    assert parsed_latin1[0].segment.title == "Transición rápida"


def test_segments_to_text_roundtrip():
    segments = [
        ClipSegment(10.0, 25.0, "Salida"),
        ClipSegment(3665.5, 3690.0, ""),
    ]
    text = segments_to_text(segments)
    assert text == "00:10 - 00:25 Salida\n1:01:05.5 - 1:01:30"
    assert format_timestamp(0) == "00:00"
    assert format_timestamp(3600) == "1:00:00"
