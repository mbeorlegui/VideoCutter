"""Qt background worker to run download + FFmpeg pipeline off the UI thread."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from videocutter.application.job_runner import JobRunner
from videocutter.application.ports import (
    CancelToken,
    JobCancelledError,
    SegmentDurationError,
    VideoDownloadError,
)
from videocutter.domain.models import ClipSegment, ExportOptions, JobProgress, JobResult, VideoSource


class ProcessingWorker(QObject):
    """Runs JobRunner in a dedicated QThread and emits typed Qt signals."""

    progress_changed = Signal(object)  # JobProgress
    finished = Signal(object)  # JobResult
    duration_error = Signal(object)  # list[ValidationIssue]
    download_failed = Signal(str, str)  # error_code, detail
    cancelled = Signal()
    failed = Signal(str)

    def __init__(
        self,
        runner: JobRunner,
        source: VideoSource,
        segments: list[ClipSegment],
        options: ExportOptions,
        cancel_token: CancelToken,
    ) -> None:
        super().__init__()
        self._runner = runner
        self._source = source
        self._segments = segments
        self._options = options
        self._cancel_token = cancel_token

    def run(self) -> None:
        try:
            result = self._runner.run(
                self._source,
                self._segments,
                self._options,
                progress_cb=self._on_progress,
                cancel_token=self._cancel_token,
            )
            self.finished.emit(result)
        except JobCancelledError:
            self.cancelled.emit()
        except SegmentDurationError as exc:
            self.duration_error.emit(exc.issues)
        except VideoDownloadError as exc:
            if exc.error_code:
                self.download_failed.emit(exc.error_code, str(exc))
            else:
                self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(str(exc))

    def _on_progress(self, progress: JobProgress) -> None:
        self.progress_changed.emit(progress)
