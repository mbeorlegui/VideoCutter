"""Unit tests for JobRunner orchestration using fake processor & downloader."""

from pathlib import Path

import pytest

from videocutter.application.job_runner import JobRunner
from videocutter.application.ports import SegmentDurationError
from videocutter.domain.models import (
    ClipSegment,
    ExportMode,
    ExportOptions,
    SourceType,
    VideoMetadata,
    VideoSource,
)


class FakeProcessor:
    def __init__(self, duration: float = 120.0) -> None:
        self.duration = duration
        self.cut_calls: list[tuple[ClipSegment, Path, bool]] = []
        self.concat_calls: list[tuple[list[Path], Path]] = []

    def is_available(self) -> bool:
        return True

    def probe(self, video_path: Path) -> VideoMetadata:
        return VideoMetadata(self.duration, 1280, 720, 30.0, True, title="Match")

    def cut_segment(
        self,
        source_path: Path,
        segment: ClipSegment,
        output_path: Path,
        metadata: VideoMetadata,
        *,
        show_title_overlay: bool = False,
        overlay_duration_seconds: float = 3.0,
        cancel_token=None,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"clip")
        self.cut_calls.append((segment, output_path, show_title_overlay))
        return output_path

    def concatenate(self, clip_paths: list[Path], output_path: Path, *, cancel_token=None) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"merged")
        self.concat_calls.append((list(clip_paths), output_path))
        return output_path


class FakeDownloader:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    def download(self, url: str, target_dir: Path, *, max_height: int = 720, progress_cb=None, cancel_token=None):
        self.calls.append((url, max_height))
        if progress_cb:
            progress_cb(50.0, "2MB/s")
            progress_cb(100.0, "")
        out = target_dir / "source_abc.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"video")
        return out, "Partido Fecha 7"


def test_job_runner_separate_local_preserves_order(tmp_path: Path):
    src = tmp_path / "partido.mp4"
    src.write_bytes(b"fake-video")
    out_dir = tmp_path / "out"

    proc = FakeProcessor(duration=300.0)
    runner = JobRunner(proc, FakeDownloader())

    segments = [
        ClipSegment(60, 75, "Segundo tiempo"),
        ClipSegment(10, 20, "Primer gol"),
    ]
    result = runner.run(
        VideoSource(SourceType.LOCAL, str(src)),
        segments,
        ExportOptions(ExportMode.SEPARATE, out_dir, show_title_overlay=True),
    )

    assert result.clips_count == 2
    assert [p.name for p in result.output_files] == [
        "01 - Segundo tiempo.mp4",
        "02 - Primer gol.mp4",
    ]
    assert all(overlay for _, _, overlay in proc.cut_calls)
    assert len(proc.concat_calls) == 0


def test_job_runner_url_concat_and_keep_original(tmp_path: Path):
    out_dir = tmp_path / "out"
    proc = FakeProcessor(duration=300.0)
    dl = FakeDownloader()
    runner = JobRunner(proc, dl)

    segments = [ClipSegment(10, 20, "Salida"), ClipSegment(40, 55, "Gol")]
    result = runner.run(
        VideoSource(SourceType.URL, "https://youtu.be/abc123", download_resolution=720, keep_downloaded_source=True),
        segments,
        ExportOptions(ExportMode.CONCAT, out_dir, show_title_overlay=True),
    )

    assert dl.calls == [("https://youtu.be/abc123", 720)]
    assert len(result.output_files) == 1
    assert result.output_files[0].name == "Partido Fecha 7_unido.mp4"
    assert result.downloaded_source_path is not None
    assert result.downloaded_source_path.is_file()
    assert len(proc.concat_calls) == 1


def test_job_runner_rejects_segment_exceeding_duration(tmp_path: Path):
    src = tmp_path / "short.mp4"
    src.write_bytes(b"fake")
    runner = JobRunner(FakeProcessor(duration=30.0), FakeDownloader())

    with pytest.raises(SegmentDurationError) as exc_info:
        runner.run(
            VideoSource(SourceType.LOCAL, str(src)),
            [ClipSegment(5, 10, "OK"), ClipSegment(25, 45, "Past end")],
            ExportOptions(ExportMode.CONCAT, tmp_path / "out"),
        )

    assert [i.row_index for i in exc_info.value.issues] == [1]
