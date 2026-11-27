"""Modal progress dialog with live stage updates, elapsed timer, and clean cancellation."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from videocutter.domain.models import JobProgress
from videocutter.i18n import Translator
from videocutter.ui.icons import render_svg_pixmap
from videocutter.ui.theme import LIGHT_THEME, ThemePalette, apply_windows_titlebar_theme


def format_elapsed_time(total_seconds: float) -> str:
    """Format elapsed seconds as MM:SS (or HH:MM:SS when >= 1 hour)."""
    secs = max(0, int(total_seconds))
    hours, rem = divmod(secs, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


class ProgressDialog(QDialog):
    cancel_requested = Signal()

    def __init__(
        self,
        translator: Translator,
        parent=None,
        theme: ThemePalette = LIGHT_THEME,
    ) -> None:
        super().__init__(parent)
        self._tr = translator
        self._theme = theme
        self._cancelling = False
        self._started_at = time.monotonic()
        self._final_elapsed: float | None = None

        self.setModal(True)
        self.setFixedWidth(480)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        self._stage_label = QLabel()
        self._stage_label.setObjectName("DialogStageTitle")
        self._stage_label.setWordWrap(True)

        self._pct_label = QLabel("0%")
        self._pct_label.setProperty("class", "FieldLabel")
        self._pct_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        top_row.addWidget(self._stage_label, stretch=1)
        top_row.addWidget(self._pct_label)

        self._detail_label = QLabel()
        self._detail_label.setProperty("class", "MutedLabel")
        self._detail_label.setWordWrap(True)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(False)

        footer_row = QHBoxLayout()
        footer_row.setContentsMargins(0, 6, 0, 0)
        footer_row.setSpacing(6)

        self._clock_icon = QLabel()
        self._clock_icon.setFixedSize(14, 14)
        self._clock_icon.setPixmap(render_svg_pixmap("clock", theme.text_muted, size=14))

        self._elapsed_label = QLabel()
        self._elapsed_label.setProperty("class", "MutedLabel")

        self._cancel_btn = QPushButton()
        self._cancel_btn.setObjectName("DangerGhostButton")
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self._on_cancel_clicked)

        footer_row.addWidget(self._clock_icon)
        footer_row.addWidget(self._elapsed_label)
        footer_row.addStretch()
        footer_row.addWidget(self._cancel_btn)

        layout.addLayout(top_row)
        layout.addWidget(self._detail_label)
        layout.addWidget(self._progress_bar)
        layout.addLayout(footer_row)

        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._refresh_elapsed_label)
        self._elapsed_timer.start()

        self.retranslate()
        apply_windows_titlebar_theme(self, theme.is_dark)

    @property
    def elapsed_seconds(self) -> float:
        if self._final_elapsed is not None:
            return self._final_elapsed
        return max(0.0, time.monotonic() - self._started_at)

    def _refresh_elapsed_label(self) -> None:
        formatted = format_elapsed_time(self.elapsed_seconds)
        self._elapsed_label.setText(self._tr.t("progress.elapsed", elapsed=formatted))

    def retranslate(self) -> None:
        self.setWindowTitle(self._tr.t("progress.title"))
        self._stage_label.setText(self._tr.t("progress.stage_probing"))
        self._cancel_btn.setText(
            self._tr.t("progress.cancelling") if self._cancelling else self._tr.t("progress.cancel")
        )
        self._refresh_elapsed_label()

    def update_progress(self, progress: JobProgress) -> None:
        pct = int(max(0, min(100, progress.percent)))
        self._progress_bar.setValue(pct)
        self._pct_label.setText(f"{pct}%")
        if progress.stage == "downloading":
            dl_pct = (
                min(100.0, progress.percent / 0.35)
                if progress.percent <= 35.0
                else progress.percent
            )
            self._stage_label.setText(self._tr.t("progress.stage_downloading", percent=dl_pct))
        elif progress.stage == "probing":
            self._stage_label.setText(self._tr.t("progress.stage_probing"))
        elif progress.stage == "cutting":
            self._stage_label.setText(
                self._tr.t(
                    "progress.stage_cutting",
                    current=progress.current_clip,
                    total=progress.total_clips,
                )
            )
        elif progress.stage == "concatenating":
            self._stage_label.setText(self._tr.t("progress.stage_concatenating"))
        elif progress.stage == "done":
            self._stage_label.setText(self._tr.t("progress.stage_done"))
            self._progress_bar.setValue(100)
            self._pct_label.setText("100%")
            self._final_elapsed = self.elapsed_seconds
            self._elapsed_timer.stop()

        self._detail_label.setText(progress.detail)
        self._refresh_elapsed_label()

    def _on_cancel_clicked(self) -> None:
        if self._cancelling:
            return
        self._cancelling = True
        self._cancel_btn.setEnabled(False)
        self._cancel_btn.setText(self._tr.t("progress.cancelling"))
        self.cancel_requested.emit()

    def closeEvent(self, event) -> None:
        self._elapsed_timer.stop()
        super().closeEvent(event)
