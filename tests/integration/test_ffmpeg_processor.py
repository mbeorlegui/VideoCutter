"""Integration tests for real FFmpeg cutting, 3-second title overlay, and concatenation."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from videocutter.application.job_runner import JobRunner
from videocutter.config import get_ffmpeg_path, get_ffprobe_path
from videocutter.domain.models import ClipSegment, ExportMode, ExportOptions, SourceType, VideoSource
from videocutter.infrastructure.ffmpeg_processor import FFmpegProcessor
from videocutter.infrastructure.ytdlp_downloader import YtDlpDownloader


def _create_synthetic_video(ffmpeg: Path, output_path: Path, duration_sec: int = 12) -> Path:
    cmd = [
        str(ffmpeg),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc=duration={duration_sec}:size=640x360:rate=25",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=440:duration={duration_sec}",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(output_path),
    ]
    subprocess.run(cmd, check=True)
    return output_path


@pytest.mark.integration
def test_ffmpeg_exact_cut_overlay_and_concat(tmp_path: Path):
    ffmpeg = get_ffmpeg_path()
    ffprobe = get_ffprobe_path()
    if not (ffmpeg.is_file() and ffprobe.is_file()):
        pytest.skip("FFmpeg binaries not present yet.")

    source = _create_synthetic_video(ffmpeg, tmp_path / "match.mp4", duration_sec=12)
    processor = FFmpegProcessor(ffmpeg, ffprobe)
    runner = JobRunner(processor, YtDlpDownloader(ffmpeg))

    meta = processor.probe(source)
    assert meta.duration_seconds == pytest.approx(12.0, abs=0.5)
    assert meta.width == 640
    assert meta.height == 360
    assert meta.has_audio is True

    # Deliberately out-of-chronological order + Spanish/Italian accented titles & colons
    segments = [
        ClipSegment(7.0, 10.5, "2T: Presión alta & recuperación"),
        ClipSegment(1.0, 3.0, "1T: Salida desde el fondo (Più veloce)"),
    ]

    # 1. Concatenated mode with 3-second top corner title overlay
    concat_out = tmp_path / "out_concat"
    res_concat = runner.run(
        VideoSource(SourceType.LOCAL, str(source)),
        segments,
        ExportOptions(
            mode=ExportMode.CONCAT,
            output_dir=concat_out,
            output_name="Resumen_Partido",
            show_title_overlay=True,
            overlay_duration_seconds=3.0,
        ),
    )
    assert len(res_concat.output_files) == 1
    merged = res_concat.output_files[0]
    assert merged.is_file()
    merged_meta = processor.probe(merged)
    # 3.5s + 2.0s = 5.5s expected exact duration
    assert merged_meta.duration_seconds == pytest.approx(5.5, abs=0.35)

    # 2. Separate mode with title-based filenames in exact coach order
    sep_out = tmp_path / "out_sep"
    res_sep = runner.run(
        VideoSource(SourceType.LOCAL, str(source)),
        segments,
        ExportOptions(
            mode=ExportMode.SEPARATE,
            output_dir=sep_out,
            output_name="Fecha1",
            show_title_overlay=True,
        ),
    )
    assert len(res_sep.output_files) == 2
    assert res_sep.output_files[0].name.startswith("01 - 2T Presión alta")
    assert res_sep.output_files[1].name.startswith("02 - 1T Salida desde el fondo")
    assert processor.probe(res_sep.output_files[0]).duration_seconds == pytest.approx(3.5, abs=0.25)
    assert processor.probe(res_sep.output_files[1]).duration_seconds == pytest.approx(2.0, abs=0.25)
