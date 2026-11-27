"""End-to-end video cutting job orchestration."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from videocutter.application.ports import (
    CancelToken,
    ProgressCallback,
    SegmentDurationError,
    VideoDownloader,
    VideoProcessingError,
    VideoProcessor,
)
from videocutter.domain.models import (
    ClipSegment,
    ExportMode,
    ExportOptions,
    JobProgress,
    JobResult,
    SourceType,
    VideoSource,
)
from videocutter.domain.validators import (
    build_unique_clip_filenames,
    sanitize_filename,
    validate_segments_against_duration,
)


def _unique_path(path: Path) -> Path:
    """Avoid overwriting existing output files silently? Actually allow overwrite on same match
    only when desired; helper ensures parent exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


class JobRunner:
    """Coordinates download (if URL), probing, validation, cutting, and concatenation."""

    def __init__(self, processor: VideoProcessor, downloader: VideoDownloader) -> None:
        self._processor = processor
        self._downloader = downloader

    def run(
        self,
        source: VideoSource,
        segments: list[ClipSegment],
        options: ExportOptions,
        *,
        progress_cb: ProgressCallback | None = None,
        cancel_token: CancelToken | None = None,
    ) -> JobResult:
        if not segments:
            raise VideoProcessingError("At least one clip segment is required.")
        if not self._processor.is_available():
            raise VideoProcessingError("FFmpeg / FFprobe binaries are not available.")

        def _emit(
            stage: str,
            percent: float,
            current_clip: int = 0,
            total_clips: int = len(segments),
            detail: str = "",
        ) -> None:
            if progress_cb:
                progress_cb(
                    JobProgress(
                        stage=stage,
                        percent=percent,
                        current_clip=current_clip,
                        total_clips=total_clips,
                        detail=detail,
                    )
                )

        options.output_dir.mkdir(parents=True, exist_ok=True)
        temp_root = Path(tempfile.mkdtemp(prefix="videocutter_job_"))
        downloaded_source_saved: Path | None = None

        try:
            if cancel_token:
                cancel_token.raise_if_cancelled()

            # 1. Resolve source video
            if source.source_type == SourceType.LOCAL:
                source_path = Path(source.value)
                if not source_path.is_file():
                    raise VideoProcessingError(f"Source video file not found: {source_path}")
                inferred_name = source_path.stem
                base_progress = 0.0
                cut_weight = 90.0 if options.mode == ExportMode.CONCAT else 95.0
            else:
                download_dir = temp_root / "download"
                _emit("downloading", 0.0)

                def _on_dl_progress(pct: float, detail: str) -> None:
                    _emit("downloading", pct * 0.35, detail=detail)

                source_path, dl_title = self._downloader.download(
                    source.value,
                    download_dir,
                    max_height=source.download_resolution,
                    progress_cb=_on_dl_progress,
                    cancel_token=cancel_token,
                )
                inferred_name = dl_title or source_path.stem
                base_progress = 35.0
                cut_weight = 55.0 if options.mode == ExportMode.CONCAT else 60.0

                if source.keep_downloaded_source:
                    safe_dl_name = sanitize_filename(
                        options.output_name or inferred_name,
                        fallback="video_descargado",
                    )
                    ext = source_path.suffix or ".mp4"
                    saved_target = options.output_dir / f"{safe_dl_name}_original{ext}"
                    shutil.copy2(source_path, saved_target)
                    downloaded_source_saved = saved_target

            if cancel_token:
                cancel_token.raise_if_cancelled()

            # 2. Probe source metadata and validate segments against real duration
            _emit("probing", base_progress + 2.0)
            metadata = self._processor.probe(source_path)

            duration_issues = validate_segments_against_duration(segments, metadata.duration_seconds)
            if duration_issues:
                raise SegmentDurationError(duration_issues)

            base_name = sanitize_filename(
                options.output_name.strip() or inferred_name,
                fallback="VideoCutter_output",
            )

            # 3. Cut all clips in the exact order provided by the coach
            total = len(segments)
            filenames = build_unique_clip_filenames(segments)
            total_clip_duration = sum(s.duration_seconds for s in segments)

            if options.mode == ExportMode.SEPARATE:
                target_folder = options.output_dir / f"{base_name}_clips"
                target_folder.mkdir(parents=True, exist_ok=True)
                output_files: list[Path] = []
                for idx, (segment, filename) in enumerate(zip(segments, filenames), start=1):
                    if cancel_token:
                        cancel_token.raise_if_cancelled()
                    pct = base_progress + 5.0 + (cut_weight * (idx - 1) / total)
                    _emit("cutting", pct, current_clip=idx, total_clips=total, detail=segment.title)
                    clip_out = _unique_path(target_folder / filename)
                    self._processor.cut_segment(
                        source_path,
                        segment,
                        clip_out,
                        metadata,
                        show_title_overlay=options.show_title_overlay,
                        overlay_duration_seconds=options.overlay_duration_seconds,
                        cancel_token=cancel_token,
                    )
                    output_files.append(clip_out)

                _emit("done", 100.0, current_clip=total, total_clips=total)
                return JobResult(
                    output_files=output_files,
                    output_dir=target_folder,
                    clips_count=total,
                    total_duration_seconds=total_clip_duration,
                    downloaded_source_path=downloaded_source_saved,
                )

            # CONCAT mode: cut uniform clips to temp dir, then concatenate in exact order
            clips_temp_dir = temp_root / "clips"
            clips_temp_dir.mkdir(parents=True, exist_ok=True)
            temp_clips: list[Path] = []

            for idx, (segment, filename) in enumerate(zip(segments, filenames), start=1):
                if cancel_token:
                    cancel_token.raise_if_cancelled()
                pct = base_progress + 3.0 + (cut_weight * (idx - 1) / total)
                _emit("cutting", pct, current_clip=idx, total_clips=total, detail=segment.title)
                clip_out = clips_temp_dir / filename
                self._processor.cut_segment(
                    source_path,
                    segment,
                    clip_out,
                    metadata,
                    show_title_overlay=options.show_title_overlay,
                    overlay_duration_seconds=options.overlay_duration_seconds,
                    cancel_token=cancel_token,
                )
                temp_clips.append(clip_out)

            if cancel_token:
                cancel_token.raise_if_cancelled()

            _emit("concatenating", 95.0, current_clip=total, total_clips=total)
            final_filename = (
                f"{base_name}.mp4" if options.output_name.strip() else f"{base_name}_unido.mp4"
            )
            final_output = _unique_path(options.output_dir / final_filename)
            self._processor.concatenate(temp_clips, final_output, cancel_token=cancel_token)

            _emit("done", 100.0, current_clip=total, total_clips=total)
            return JobResult(
                output_files=[final_output],
                output_dir=options.output_dir,
                clips_count=total,
                total_duration_seconds=total_clip_duration,
                downloaded_source_path=downloaded_source_saved,
            )
        finally:
            shutil.rmtree(temp_root, ignore_errors=True)
