"""Video downloader adapter backed by yt-dlp."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import yt_dlp

from videocutter.application.ports import CancelToken, JobCancelledError, VideoDownloadError


class _SilentLogger:
    def debug(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


class YtDlpDownloader:
    """Downloads YouTube or direct/supported URLs using yt-dlp and bundled FFmpeg."""

    def __init__(self, ffmpeg_path: Path | None = None) -> None:
        self._ffmpeg_path = ffmpeg_path

    @staticmethod
    def build_format_selector(max_height: int) -> str:
        if max_height and max_height > 0:
            return (
                f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/"
                f"bestvideo[height<={max_height}]+bestaudio/"
                f"best[height<={max_height}]/best"
            )
        return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"

    def download(
        self,
        url: str,
        target_dir: Path,
        *,
        max_height: int = 720,
        progress_cb: Callable[[float, str], None] | None = None,
        cancel_token: CancelToken | None = None,
    ) -> tuple[Path, str]:
        if cancel_token:
            cancel_token.raise_if_cancelled()

        target_dir.mkdir(parents=True, exist_ok=True)
        downloaded_path: Path | None = None

        def _progress_hook(status: dict[str, Any]) -> None:
            nonlocal downloaded_path
            if cancel_token and cancel_token.is_cancelled:
                raise JobCancelledError("Download cancelled by user.")

            state = status.get("status")
            if state == "downloading":
                total = status.get("total_bytes") or status.get("total_bytes_estimate") or 0
                downloaded = status.get("downloaded_bytes") or 0
                percent = (downloaded / total * 100.0) if total > 0 else 0.0
                speed_str = status.get("_speed_str", "").strip()
                if progress_cb:
                    progress_cb(min(100.0, max(0.0, percent)), speed_str)
            elif state == "finished":
                filename = status.get("filename")
                if filename:
                    downloaded_path = Path(filename)
                if progress_cb:
                    progress_cb(100.0, "")

        ydl_opts: dict[str, Any] = {
            "format": self.build_format_selector(max_height),
            "outtmpl": str(target_dir / "source_%(id)s.%(ext)s"),
            "merge_output_format": "mp4",
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "logger": _SilentLogger(),
            "progress_hooks": [_progress_hook],
            "retries": 3,
            "fragment_retries": 3,
        }
        if self._ffmpeg_path and self._ffmpeg_path.is_file():
            ydl_opts["ffmpeg_location"] = str(self._ffmpeg_path.parent)

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                if cancel_token:
                    cancel_token.raise_if_cancelled()
                title = str((info or {}).get("title") or "")
                prepared = Path(ydl.prepare_filename(info)) if info else None
        except JobCancelledError:
            raise
        except Exception as exc:
            raise VideoDownloadError(str(exc)) from exc

        # Resolve final merged path (yt-dlp may merge into .mp4 even if prepared had .webm/.mkv)
        candidates: list[Path] = []
        if prepared:
            candidates.append(prepared.with_suffix(".mp4"))
            candidates.append(prepared)
        if downloaded_path:
            candidates.append(downloaded_path.with_suffix(".mp4"))
            candidates.append(downloaded_path)

        for candidate in candidates:
            if candidate.is_file():
                return candidate, title

        # Fallback: locate the largest media file created inside target_dir
        media_files = [p for p in target_dir.iterdir() if p.is_file() and not p.name.endswith(".part")]
        if media_files:
            largest = max(media_files, key=lambda p: p.stat().st_size)
            return largest, title

        raise VideoDownloadError("Downloaded file could not be located.")
