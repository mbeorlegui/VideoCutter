"""Application-layer ports, exceptions, and cancellation primitives."""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path
from typing import Callable, Protocol

from videocutter.domain.models import (
    ClipSegment,
    JobProgress,
    ValidationIssue,
    VideoMetadata,
)


class JobCancelledError(Exception):
    """Raised when the user cancels an active download or video processing job."""


class VideoProcessingError(Exception):
    """Raised when FFmpeg or FFprobe fails."""


class VideoDownloadError(Exception):
    """Raised when downloading a video from a URL fails."""

    def __init__(self, message: str, error_code: str | None = None) -> None:
        super().__init__(message)
        self.error_code = error_code


class SegmentDurationError(Exception):
    """Raised when one or more segments exceed the actual source video duration."""

    def __init__(self, issues: list[ValidationIssue]) -> None:
        super().__init__("One or more segments exceed the video duration.")
        self.issues = issues


class CancelToken:
    """Thread-safe cancellation token that can also terminate active subprocesses."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._active_processes: set[subprocess.Popen[bytes] | subprocess.Popen[str]] = set()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self._event.is_set():
            raise JobCancelledError("Operation cancelled by user.")

    def register_process(self, proc: subprocess.Popen) -> None:
        with self._lock:
            self._active_processes.add(proc)
            if self._event.is_set():
                self._terminate_process(proc)

    def unregister_process(self, proc: subprocess.Popen) -> None:
        with self._lock:
            self._active_processes.discard(proc)

    def cancel(self) -> None:
        self._event.set()
        with self._lock:
            for proc in list(self._active_processes):
                self._terminate_process(proc)

    @staticmethod
    def _terminate_process(proc: subprocess.Popen) -> None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except Exception:
            pass


ProgressCallback = Callable[[JobProgress], None]


class VideoProcessor(Protocol):
    def is_available(self) -> bool: ...

    def probe(self, video_path: Path) -> VideoMetadata: ...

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
    ) -> Path: ...

    def concatenate(
        self,
        clip_paths: list[Path],
        output_path: Path,
        *,
        cancel_token: CancelToken | None = None,
    ) -> Path: ...


class VideoDownloader(Protocol):
    def download(
        self,
        url: str,
        target_dir: Path,
        *,
        max_height: int = 720,
        progress_cb: Callable[[float, str], None] | None = None,
        cancel_token: CancelToken | None = None,
    ) -> tuple[Path, str]: ...
