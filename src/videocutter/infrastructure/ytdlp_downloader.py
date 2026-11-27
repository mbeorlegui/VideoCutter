"""Video downloader adapter backed by yt-dlp with fast network & URL diagnostics."""

from __future__ import annotations

import re
import socket
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

import yt_dlp

from videocutter.application.ports import CancelToken, JobCancelledError, VideoDownloadError

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

_NETWORK_ERROR_PATTERNS = (
    "getaddrinfo failed",
    "failed to resolve",
    "name or service not known",
    "temporary failure in name resolution",
    "nodename nor servname provided",
    "network is unreachable",
    "no route to host",
    "nameresolutionerror",
    "transporterror",
    "connectionerror",
    "connection refused",
    "connectionrefusederror",
    "connection reset",
    "connectionreseterror",
    "connection aborted",
    "connectionabortederror",
    "brokenpipeerror",
    "remotedisconnected",
    "incompleteread",
    "timed out",
    "timeout",
    "unable to download api page",
    "unable to download webpage",
    "urlopen error",
    "ssl: ",
)

_UNAVAILABLE_ERROR_PATTERNS = (
    "unsupported url",
    "video unavailable",
    "this video is unavailable",
    "this video isn't available",
    "private video",
    "video has been removed",
    "incomplete youtube id",
    "http error 404",
    "404: not found",
    "not found",
    "does not exist",
    "is not available",
    "sign in to confirm",
    "members-only",
)


def _extract_youtube_video_id_candidate(url: str) -> str | None:
    """Return the video ID token if the URL targets a single YouTube video, else None."""
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    path_parts = [p for p in parsed.path.split("/") if p]

    if host == "youtu.be" and path_parts:
        return path_parts[0]

    if host in {"youtube.com", "youtube-nocookie.com"}:
        if path_parts and path_parts[0] == "watch":
            qs = parse_qs(parsed.query)
            v_vals = qs.get("v")
            if v_vals:
                return v_vals[0]
            return ""  # /watch without a valid v= parameter
        if len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live"}:
            return path_parts[1]

    return None


def is_malformed_youtube_video_url(url: str) -> bool:
    """Return True if a YouTube single-video URL clearly has a truncated/invalid video ID."""
    candidate = _extract_youtube_video_id_candidate(url)
    if candidate is None:
        return False
    return not bool(_YOUTUBE_ID_RE.match(candidate))


def classify_download_error(raw_message: str, *, had_progress: bool = False) -> str | None:
    """Map raw yt-dlp/network exception text to a user-friendly error code."""
    low = raw_message.lower()

    # Check unavailability first when not a transport/DNS failure
    is_network = any(pat in low for pat in _NETWORK_ERROR_PATTERNS)
    is_unavailable = any(pat in low for pat in _UNAVAILABLE_ERROR_PATTERNS)

    if is_network:
        # DNS failures always mean offline/no internet; mid-download transport errors mean connection lost
        if had_progress and "getaddrinfo" not in low and "failed to resolve" not in low:
            return "CONNECTION_LOST"
        if had_progress:
            return "CONNECTION_LOST"
        return "NO_INTERNET"

    if is_unavailable:
        return "VIDEO_UNAVAILABLE"

    return None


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

    @staticmethod
    def _verify_host_reachable(url: str) -> None:
        """Fail fast with NO_INTERNET if DNS resolution fails before invoking yt-dlp."""
        host = urlparse(url.strip()).hostname
        if not host:
            return
        try:
            socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise VideoDownloadError(str(exc), error_code="NO_INTERNET") from exc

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

        # 1. Fail fast if offline
        self._verify_host_reachable(url)

        # 2. Fail fast if a YouTube URL clearly has a truncated/invalid video ID
        if is_malformed_youtube_video_url(url):
            raise VideoDownloadError(
                f"Invalid or incomplete YouTube video URL: {url}",
                error_code="VIDEO_UNAVAILABLE",
            )

        target_dir.mkdir(parents=True, exist_ok=True)
        downloaded_path: Path | None = None
        had_progress = False

        def _progress_hook(status: dict[str, Any]) -> None:
            nonlocal downloaded_path, had_progress
            if cancel_token and cancel_token.is_cancelled:
                raise JobCancelledError("Download cancelled by user.")

            state = status.get("status")
            if state == "downloading":
                total = status.get("total_bytes") or status.get("total_bytes_estimate") or 0
                downloaded = status.get("downloaded_bytes") or 0
                if downloaded > 0:
                    had_progress = True
                percent = (downloaded / total * 100.0) if total > 0 else 0.0
                speed_str = status.get("_speed_str", "").strip()
                if progress_cb:
                    progress_cb(min(100.0, max(0.0, percent)), speed_str)
            elif state == "finished":
                had_progress = True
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
            "socket_timeout": 15,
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
        except VideoDownloadError:
            raise
        except Exception as exc:
            raw = str(exc)
            code = classify_download_error(raw, had_progress=had_progress)
            raise VideoDownloadError(raw, error_code=code) from exc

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
        media_files = [
            p for p in target_dir.iterdir() if p.is_file() and not p.name.endswith(".part")
        ]
        if media_files:
            largest = max(media_files, key=lambda p: p.stat().st_size)
            return largest, title

        raise VideoDownloadError("Downloaded file could not be located.")
