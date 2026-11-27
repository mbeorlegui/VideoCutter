"""FFmpeg / FFprobe video processor with exact cutting and 3-second title overlay."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

from videocutter.application.ports import CancelToken, JobCancelledError, VideoProcessingError
from videocutter.domain.models import ClipSegment, VideoMetadata

_SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _escape_ffmpeg_filter_path(path: Path) -> str:
    """Escape a filesystem path for FFmpeg filter option values (e.g. fontfile, textfile)."""
    posix = path.resolve().as_posix()
    return posix.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def _find_system_font() -> Path | None:
    """Locate a crisp sans-serif font on Windows/Linux for FFmpeg drawtext."""
    candidates = [
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _wrap_overlay_title(title: str, max_chars: int = 42, max_lines: int = 3) -> str:
    wrapped = textwrap.wrap(title.strip(), width=max_chars)
    if not wrapped:
        return ""
    if len(wrapped) > max_lines:
        wrapped = wrapped[:max_lines]
        if len(wrapped[-1]) > max_chars - 3:
            wrapped[-1] = wrapped[-1][: max_chars - 3].rstrip() + "..."
        else:
            wrapped[-1] = wrapped[-1] + "..."
    return "\n".join(wrapped)


def _parse_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 30.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        try:
            den_val = float(den)
            return float(num) / den_val if den_val > 0 else 30.0
        except ValueError:
            return 30.0
    try:
        return float(rate_str)
    except ValueError:
        return 30.0


class FFmpegProcessor:
    """Concrete VideoProcessor backed by bundled ffmpeg and ffprobe binaries."""

    def __init__(self, ffmpeg_path: Path, ffprobe_path: Path) -> None:
        self._ffmpeg = ffmpeg_path
        self._ffprobe = ffprobe_path

    @property
    def ffmpeg_path(self) -> Path:
        return self._ffmpeg

    @property
    def ffprobe_path(self) -> Path:
        return self._ffprobe

    def is_available(self) -> bool:
        return self._ffmpeg.is_file() and self._ffprobe.is_file()

    def _run(self, cmd: list[str], cancel_token: CancelToken | None = None) -> tuple[str, str]:
        if cancel_token:
            cancel_token.raise_if_cancelled()

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_SUBPROCESS_FLAGS,
        )
        if cancel_token:
            cancel_token.register_process(proc)
        try:
            stdout, stderr = proc.communicate()
        finally:
            if cancel_token:
                cancel_token.unregister_process(proc)

        if cancel_token and cancel_token.is_cancelled:
            raise JobCancelledError("FFmpeg operation cancelled.")

        if proc.returncode != 0:
            raise VideoProcessingError(stderr.strip() or f"FFmpeg exited with code {proc.returncode}")

        return stdout, stderr

    def probe(self, video_path: Path) -> VideoMetadata:
        if not self._ffprobe.is_file():
            raise VideoProcessingError(f"ffprobe not found: {self._ffprobe}")

        cmd = [
            str(self._ffprobe),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ]
        stdout, _ = self._run(cmd)
        try:
            payload = json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise VideoProcessingError(f"Failed to parse ffprobe output: {exc}") from exc

        streams = payload.get("streams", [])
        fmt = payload.get("format", {})

        video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        if not video_stream:
            raise VideoProcessingError("No video stream found in the selected file.")

        has_audio = any(s.get("codec_type") == "audio" for s in streams)

        duration_raw = fmt.get("duration") or video_stream.get("duration") or "0"
        try:
            duration = float(duration_raw)
        except ValueError:
            duration = 0.0

        width = int(video_stream.get("width") or 1280)
        height = int(video_stream.get("height") or 720)
        fps = _parse_fps(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate") or "30/1")
        title = str(fmt.get("tags", {}).get("title") or "")

        return VideoMetadata(
            duration_seconds=duration,
            width=width,
            height=height,
            fps=fps,
            has_audio=has_audio,
            title=title,
        )

    def cut_segment(
        self,
        source_path: Path,
        segment: ClipSegment,
        output_path: Path,
        metadata: VideoMetadata,
        *,
        show_title_overlay: bool = False,
        overlay_duration_seconds: float = 3.0,
        cancel_token: CancelToken | None = None,
    ) -> Path:
        if not self._ffmpeg.is_file():
            raise VideoProcessingError(f"ffmpeg not found: {self._ffmpeg}")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        effective_end = segment.end_seconds
        if metadata.duration_seconds > 0:
            effective_end = min(effective_end, metadata.duration_seconds)
        duration = max(0.05, effective_end - segment.start_seconds)

        overlay_file: Path | None = None
        vf_filters: list[str] = []

        try:
            if show_title_overlay and segment.title.strip():
                wrapped = _wrap_overlay_title(segment.title)
                if wrapped:
                    fd, tmp_name = tempfile.mkstemp(prefix="vc_title_", suffix=".txt")
                    os.close(fd)
                    overlay_file = Path(tmp_name)
                    overlay_file.write_text(wrapped, encoding="utf-8")

                    font_size = max(20, min(42, int(metadata.height * 0.036)))
                    escaped_textfile = _escape_ffmpeg_filter_path(overlay_file)
                    font_path = _find_system_font()
                    font_clause = (
                        f"fontfile='{_escape_ffmpeg_filter_path(font_path)}':"
                        if font_path
                        else ""
                    )
                    overlay_dur = min(overlay_duration_seconds, duration)
                    drawtext = (
                        f"drawtext={font_clause}"
                        f"textfile='{escaped_textfile}':"
                        f"fontsize={font_size}:"
                        f"fontcolor=white:"
                        f"box=1:boxcolor=black@0.72:boxborderw=14:"
                        f"shadowx=1:shadowy=1:shadowcolor=black@0.55:"
                        f"x=24:y=24:"
                        f"enable='between(t,0,{overlay_dur:.3f})'"
                    )
                    vf_filters.append(drawtext)

            cmd: list[str] = [
                str(self._ffmpeg),
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                f"{segment.start_seconds:.3f}",
                "-i",
                str(source_path),
                "-t",
                f"{duration:.3f}",
                "-map",
                "0:v:0",
            ]

            if metadata.has_audio:
                cmd.extend(["-map", "0:a:0?"])

            if vf_filters:
                cmd.extend(["-vf", ",".join(vf_filters)])

            cmd.extend(
                [
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "20",
                    "-pix_fmt",
                    "yuv420p",
                ]
            )

            if metadata.has_audio:
                cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
            else:
                cmd.append("-an")

            if segment.title.strip():
                cmd.extend(["-metadata", f"title={segment.title.strip()}"])

            cmd.extend(["-movflags", "+faststart", str(output_path)])

            self._run(cmd, cancel_token=cancel_token)
            return output_path
        finally:
            if overlay_file and overlay_file.exists():
                try:
                    overlay_file.unlink()
                except OSError:
                    pass

    def concatenate(
        self,
        clip_paths: list[Path],
        output_path: Path,
        *,
        cancel_token: CancelToken | None = None,
    ) -> Path:
        if not clip_paths:
            raise VideoProcessingError("No clips provided for concatenation.")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if len(clip_paths) == 1:
            shutil.copy2(clip_paths[0], output_path)
            return output_path

        fd, list_name = tempfile.mkstemp(prefix="vc_concat_", suffix=".txt")
        os.close(fd)
        list_file = Path(list_name)
        try:
            lines = []
            for clip in clip_paths:
                escaped = clip.resolve().as_posix().replace("'", r"'\''")
                lines.append(f"file '{escaped}'")
            list_file.write_text("\n".join(lines), encoding="utf-8")

            cmd = [
                str(self._ffmpeg),
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(output_path),
            ]
            self._run(cmd, cancel_token=cancel_token)
            return output_path
        finally:
            if list_file.exists():
                try:
                    list_file.unlink()
                except OSError:
                    pass
