"""Main unified workspace window for VideoCutter."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from videocutter.application.history_store import HistoryStore
from videocutter.application.job_runner import JobRunner
from videocutter.application.ports import CancelToken
from videocutter.config import (
    SUPPORTED_RESOLUTIONS,
    AppSettings,
    get_default_output_dir,
    get_ffmpeg_path,
    get_ffprobe_path,
    get_history_db_path,
    load_settings,
    save_settings,
)
from videocutter.domain.models import (
    ExportMode,
    ExportOptions,
    HistoryEntry,
    JobProgress,
    JobResult,
    SourceType,
    ValidationIssue,
    VideoSource,
    format_timestamp,
)
from videocutter.domain.validators import validate_url
from videocutter.i18n import SUPPORTED_LANGUAGES, Translator
from videocutter.infrastructure.ffmpeg_processor import FFmpegProcessor
from videocutter.infrastructure.ytdlp_downloader import YtDlpDownloader
from videocutter.ui.icons import render_brand_mark, render_svg_pixmap, render_window_icon, svg_icon
from videocutter.ui.styles import build_stylesheet
from videocutter.ui.theme import ThemePalette, apply_windows_titlebar_theme, get_theme
from videocutter.ui.widgets.controls import (
    StepBadge,
    StyledComboBox,
    ThemeToggleButton,
    ToggleSwitch,
    split_step_title,
)
from videocutter.ui.widgets.history_panel import HistoryPanel
from videocutter.ui.widgets.progress_dialog import ProgressDialog, format_elapsed_time
from videocutter.ui.widgets.segments_panel import SegmentsPanel
from videocutter.ui.workers import ProcessingWorker

_VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".flv", ".wmv"}
_TEXT_EXTENSIONS = {".txt", ".csv"}


def _open_folder_in_explorer(folder: Path, highlight_file: Path | None = None) -> None:
    if os.name == "nt":
        if highlight_file and highlight_file.is_file():
            subprocess.Popen(["explorer", "/select,", str(highlight_file.resolve())])
        else:
            os.startfile(str(folder.resolve()))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(folder.resolve())])


def _play_video_file(video_path: Path) -> None:
    if not video_path.is_file():
        return
    if os.name == "nt":
        os.startfile(str(video_path.resolve()))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(video_path.resolve())])


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._settings: AppSettings = load_settings()
        self._tr = Translator(self._settings.language)
        self._theme: ThemePalette = get_theme(self._settings.theme)
        self._history_store = HistoryStore(get_history_db_path())
        self._processor = FFmpegProcessor(get_ffmpeg_path(), get_ffprobe_path())
        self._downloader = YtDlpDownloader(get_ffmpeg_path())
        self._runner = JobRunner(self._processor, self._downloader)

        self._active_history_id: str | None = None
        self._active_thread: QThread | None = None
        self._active_worker: ProcessingWorker | None = None
        self._active_cancel_token: CancelToken | None = None
        self._progress_dialog: ProgressDialog | None = None
        self._job_started_at: float = 0.0

        self.setMinimumSize(1020, 680)
        self._apply_default_window_geometry()
        self.setAcceptDrops(True)

        self._build_ui()
        self._setup_shortcuts()
        self._apply_initial_settings()
        self._reload_history()
        self.retranslate()
        self.apply_theme(self._settings.theme, persist=False)

    def _apply_default_window_geometry(self) -> None:
        """Size and center the window proportionally so all cards fit cleanly without scrolling."""
        target_w, target_h = 1260, 820
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            if avail.width() > 0 and avail.height() > 0:
                max_w = max(self.minimumWidth(), int(avail.width() * 0.92))
                max_h = max(self.minimumHeight(), int(avail.height() * 0.92))
                target_w = min(target_w, max_w)
                target_h = min(target_h, max_h)
                self.resize(target_w, target_h)
                x = avail.x() + max(0, (avail.width() - target_w) // 2)
                y = avail.y() + max(0, (avail.height() - target_h) // 2)
                self.move(x, y)
                return
        self.resize(target_w, target_h)

    @property
    def current_theme(self) -> str:
        return self._theme.name

    def _setup_shortcuts(self) -> None:
        self._theme_shortcut = QShortcut(QKeySequence("Ctrl+Shift+L"), self)
        self._theme_shortcut.activated.connect(self.toggle_theme)

        self._browse_shortcut = QShortcut(QKeySequence("Ctrl+O"), self)
        self._browse_shortcut.activated.connect(self._on_browse_video)

        self._import_shortcut = QShortcut(QKeySequence("Ctrl+I"), self)
        self._import_shortcut.activated.connect(self._segments_panel._on_import_txt)

        self._new_shortcut = QShortcut(QKeySequence("Ctrl+N"), self)
        self._new_shortcut.activated.connect(self._reset_workspace)

        self._process_shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        self._process_shortcut.activated.connect(self._on_process_shortcut)

    def _on_process_shortcut(self) -> None:
        if self._process_btn.isEnabled():
            self._on_process_clicked()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Top Studio Header Bar
        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setFixedHeight(56)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 9, 18, 9)
        header_layout.setSpacing(10)

        self._brand_logo = QLabel()
        self._brand_logo.setFixedSize(34, 34)

        self._app_title = QLabel()
        self._app_title.setObjectName("AppTitle")

        header_divider = QFrame()
        header_divider.setObjectName("HeaderDivider")
        header_divider.setFixedHeight(18)

        self._app_subtitle = QLabel()
        self._app_subtitle.setObjectName("AppSubtitle")

        header_layout.addWidget(self._brand_logo)
        header_layout.addWidget(self._app_title)
        header_layout.addWidget(header_divider)
        header_layout.addWidget(self._app_subtitle)
        header_layout.addStretch()

        # Quick Theme Toggle Pill
        self._theme_toggle_btn = ThemeToggleButton()
        self._theme_toggle_btn.clicked.connect(self.toggle_theme)
        header_layout.addWidget(self._theme_toggle_btn)

        # Language Selector Pill
        lang_pill = QFrame()
        lang_pill.setObjectName("LangPill")
        lang_pill_layout = QHBoxLayout(lang_pill)
        lang_pill_layout.setContentsMargins(10, 0, 4, 0)
        lang_pill_layout.setSpacing(4)

        self._lang_icon = QLabel()
        self._lang_icon.setFixedSize(14, 14)

        self._lang_combo = StyledComboBox()
        self._lang_combo.setObjectName("LangCombo")
        for code, display in SUPPORTED_LANGUAGES:
            self._lang_combo.addItem(display, code)
        self._lang_combo.currentIndexChanged.connect(self._on_language_changed)

        lang_pill_layout.addWidget(self._lang_icon)
        lang_pill_layout.addWidget(self._lang_combo)
        header_layout.addWidget(lang_pill)

        root_layout.addWidget(header)

        # Body: History sidebar (left) + unified workspace (right)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self._history_panel = HistoryPanel(self._tr)
        self._history_panel.entry_selected.connect(self._load_history_entry)
        self._history_panel.entry_deleted.connect(self._delete_history_entry)
        self._history_panel.new_session_requested.connect(self._reset_workspace)
        body.addWidget(self._history_panel)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._workspace_canvas = QWidget()
        self._workspace_canvas.setObjectName("WorkspaceCanvas")
        self._workspace_canvas.setProperty("dragActive", False)

        ws_layout = QVBoxLayout(self._workspace_canvas)
        ws_layout.setContentsMargins(20, 14, 20, 14)
        ws_layout.setSpacing(12)

        # --- Card 1: Source video ---
        ws_layout.addWidget(self._build_source_card())

        # --- Card 2: Moments / timestamps ---
        self._segments_panel = SegmentsPanel(self._tr)
        self._segments_panel.validation_changed.connect(self._on_segments_validation_changed)
        ws_layout.addWidget(self._segments_panel, stretch=1)

        # --- Card 3: Export ---
        ws_layout.addWidget(self._build_export_card())

        scroll.setWidget(self._workspace_canvas)
        body.addWidget(scroll, stretch=1)
        root_layout.addLayout(body, stretch=1)

    def _build_source_card(self) -> QFrame:
        card = QFrame()
        card.setProperty("class", "Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        self._source_step_badge = StepBadge("1")
        self._source_section_label = QLabel()
        self._source_section_label.setProperty("class", "SectionTitle")
        top_row.addWidget(self._source_step_badge)
        top_row.addWidget(self._source_section_label)
        top_row.addStretch()

        # Modern Segmented Control: Local File vs Link / YouTube
        seg_track = QFrame()
        seg_track.setProperty("class", "SegmentedTrack")
        seg_layout = QHBoxLayout(seg_track)
        seg_layout.setContentsMargins(2, 2, 2, 2)
        seg_layout.setSpacing(2)

        self._radio_local = QPushButton()
        self._radio_local.setProperty("class", "SegmentedOption")
        self._radio_local.setCheckable(True)
        self._radio_local.setCursor(Qt.CursorShape.PointingHandCursor)
        self._radio_local.setIconSize(QSize(14, 14))

        self._radio_url = QPushButton()
        self._radio_url.setProperty("class", "SegmentedOption")
        self._radio_url.setCheckable(True)
        self._radio_url.setCursor(Qt.CursorShape.PointingHandCursor)
        self._radio_url.setIconSize(QSize(14, 14))

        self._source_group = QButtonGroup(self)
        self._source_group.setExclusive(True)
        self._source_group.addButton(self._radio_local)
        self._source_group.addButton(self._radio_url)
        self._radio_local.setChecked(True)
        self._radio_local.toggled.connect(self._update_source_mode_visibility)

        seg_layout.addWidget(self._radio_local)
        seg_layout.addWidget(self._radio_url)
        top_row.addWidget(seg_track)
        layout.addLayout(top_row)

        # Local source row
        self._local_container = QWidget()
        local_col = QVBoxLayout(self._local_container)
        local_col.setContentsMargins(0, 0, 0, 0)
        local_col.setSpacing(8)

        local_row = QHBoxLayout()
        local_row.setSpacing(8)
        self._local_path_edit = QLineEdit()
        self._local_path_edit.textChanged.connect(self._check_missing_local_file)
        self._browse_video_btn = QPushButton()
        self._browse_video_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._browse_video_btn.setIconSize(QSize(15, 15))
        self._browse_video_btn.clicked.connect(self._on_browse_video)
        local_row.addWidget(self._local_path_edit, stretch=1)
        local_row.addWidget(self._browse_video_btn)

        self._missing_file_frame = QFrame()
        self._missing_file_frame.setObjectName("WarningBannerFrame")
        warn_layout = QHBoxLayout(self._missing_file_frame)
        warn_layout.setContentsMargins(11, 8, 11, 8)
        warn_layout.setSpacing(8)
        self._missing_file_icon = QLabel()
        self._missing_file_icon.setFixedSize(16, 16)
        self._missing_file_banner = QLabel()
        self._missing_file_banner.setObjectName("WarningBanner")
        self._missing_file_banner.setWordWrap(True)
        warn_layout.addWidget(self._missing_file_icon)
        warn_layout.addWidget(self._missing_file_banner, stretch=1)
        self._missing_file_frame.setVisible(False)

        local_col.addLayout(local_row)
        local_col.addWidget(self._missing_file_frame)
        layout.addWidget(self._local_container)

        # URL source row
        self._url_container = QWidget()
        url_col = QVBoxLayout(self._url_container)
        url_col.setContentsMargins(0, 0, 0, 0)
        url_col.setSpacing(10)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self._url_edit = QLineEdit()
        self._url_edit.textChanged.connect(self._check_url_format_live)
        self._res_label = QLabel()
        self._res_label.setProperty("class", "FieldLabel")
        self._res_combo = StyledComboBox()
        self._res_combo.setMinimumWidth(150)
        for res in SUPPORTED_RESOLUTIONS:
            self._res_combo.addItem("", res)
        url_row.addWidget(self._url_edit, stretch=1)
        url_row.addSpacing(4)
        url_row.addWidget(self._res_label)
        url_row.addWidget(self._res_combo)

        self._invalid_url_frame = QFrame()
        self._invalid_url_frame.setObjectName("WarningBannerFrame")
        url_warn_layout = QHBoxLayout(self._invalid_url_frame)
        url_warn_layout.setContentsMargins(11, 8, 11, 8)
        url_warn_layout.setSpacing(8)
        self._invalid_url_icon = QLabel()
        self._invalid_url_icon.setFixedSize(16, 16)
        self._invalid_url_banner = QLabel()
        self._invalid_url_banner.setObjectName("WarningBanner")
        self._invalid_url_banner.setWordWrap(True)
        url_warn_layout.addWidget(self._invalid_url_icon)
        url_warn_layout.addWidget(self._invalid_url_banner, stretch=1)
        self._invalid_url_frame.setVisible(False)

        self._keep_downloaded_cb = ToggleSwitch()
        url_col.addLayout(url_row)
        url_col.addWidget(self._invalid_url_frame)
        url_col.addWidget(self._keep_downloaded_cb)

        self._url_container.setVisible(False)
        layout.addWidget(self._url_container)

        return card

    def _build_export_card(self) -> QFrame:
        card = QFrame()
        card.setProperty("class", "Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(10)

        # Top row: title + Export Mode segmented control
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        self._export_step_badge = StepBadge("3")
        self._export_section_label = QLabel()
        self._export_section_label.setProperty("class", "SectionTitle")
        top_row.addWidget(self._export_step_badge)
        top_row.addWidget(self._export_section_label)
        top_row.addStretch()

        mode_track = QFrame()
        mode_track.setProperty("class", "SegmentedTrack")
        mode_layout = QHBoxLayout(mode_track)
        mode_layout.setContentsMargins(2, 2, 2, 2)
        mode_layout.setSpacing(2)

        self._radio_concat = QPushButton()
        self._radio_concat.setProperty("class", "SegmentedOption")
        self._radio_concat.setCheckable(True)
        self._radio_concat.setCursor(Qt.CursorShape.PointingHandCursor)
        self._radio_concat.setIconSize(QSize(14, 14))

        self._radio_separate = QPushButton()
        self._radio_separate.setProperty("class", "SegmentedOption")
        self._radio_separate.setCheckable(True)
        self._radio_separate.setCursor(Qt.CursorShape.PointingHandCursor)
        self._radio_separate.setIconSize(QSize(14, 14))

        self._export_mode_group = QButtonGroup(self)
        self._export_mode_group.setExclusive(True)
        self._export_mode_group.addButton(self._radio_concat)
        self._export_mode_group.addButton(self._radio_separate)
        self._radio_concat.setChecked(True)
        self._radio_concat.toggled.connect(self._refresh_segmented_icons)

        mode_layout.addWidget(self._radio_concat)
        mode_layout.addWidget(self._radio_separate)
        top_row.addWidget(mode_track)
        layout.addLayout(top_row)

        # Balanced two-column form: Output folder + Optional base name
        fields_row = QHBoxLayout()
        fields_row.setSpacing(14)

        dir_col = QVBoxLayout()
        dir_col.setSpacing(5)
        self._output_dir_label = QLabel()
        self._output_dir_label.setProperty("class", "FieldLabel")
        dir_input_row = QHBoxLayout()
        dir_input_row.setSpacing(8)
        self._output_dir_edit = QLineEdit()
        self._choose_dir_btn = QPushButton()
        self._choose_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._choose_dir_btn.setIconSize(QSize(15, 15))
        self._choose_dir_btn.clicked.connect(self._on_choose_output_dir)
        dir_input_row.addWidget(self._output_dir_edit, stretch=1)
        dir_input_row.addWidget(self._choose_dir_btn)
        dir_col.addWidget(self._output_dir_label)
        dir_col.addLayout(dir_input_row)

        name_col = QVBoxLayout()
        name_col.setSpacing(5)
        self._output_name_label = QLabel()
        self._output_name_label.setProperty("class", "FieldLabel")
        self._output_name_edit = QLineEdit()
        name_col.addWidget(self._output_name_label)
        name_col.addWidget(self._output_name_edit)

        fields_row.addLayout(dir_col, stretch=3)
        fields_row.addLayout(name_col, stretch=2)
        layout.addLayout(fields_row)

        # Title overlay toggle
        self._overlay_cb = ToggleSwitch()
        layout.addWidget(self._overlay_cb)

        # Bottom action footer: drag hint + Primary CTA button
        cta_row = QHBoxLayout()
        cta_row.setContentsMargins(0, 4, 0, 0)
        cta_row.setSpacing(8)

        self._drop_hint_icon = QLabel()
        self._drop_hint_icon.setFixedSize(14, 14)
        self._drop_hint_label = QLabel()
        self._drop_hint_label.setProperty("class", "MutedLabel")
        self._drop_hint_label.setWordWrap(True)

        cta_row.addWidget(self._drop_hint_icon)
        cta_row.addWidget(self._drop_hint_label, stretch=1)

        self._process_btn = QPushButton()
        self._process_btn.setObjectName("PrimaryButton")
        self._process_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._process_btn.setIconSize(QSize(16, 16))
        self._process_btn.setMinimumWidth(205)
        self._process_btn.clicked.connect(self._on_process_clicked)
        cta_row.addWidget(self._process_btn)
        layout.addLayout(cta_row)

        return card

    # --- Theme ---

    def toggle_theme(self) -> None:
        next_theme = "light" if self._theme.is_dark else "dark"
        self.apply_theme(next_theme, persist=True)

    def apply_theme(self, theme_name: str, persist: bool = True) -> None:
        theme = get_theme(theme_name)
        self._theme = theme
        self._settings.theme = theme.name

        stylesheet = build_stylesheet(theme.name)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(stylesheet)
        else:
            self.setStyleSheet(stylesheet)

        apply_windows_titlebar_theme(self, theme.is_dark)

        # Update brand mark, native window/taskbar icon & icons
        brand_px = render_brand_mark(theme.cta_bg, theme.cta_fg, size=34)
        self._brand_logo.setPixmap(brand_px)
        win_icon = render_window_icon(theme.cta_bg, theme.cta_fg)
        self.setWindowIcon(win_icon)
        if app is not None:
            app.setWindowIcon(win_icon)
        self._lang_icon.setPixmap(render_svg_pixmap("globe", theme.text_muted, size=14))
        self._browse_video_btn.setIcon(svg_icon("folder", theme.text_secondary, size=15))
        self._choose_dir_btn.setIcon(svg_icon("folder", theme.text_secondary, size=15))
        self._missing_file_icon.setPixmap(
            render_svg_pixmap("alert_triangle", theme.warning_text, size=15)
        )
        self._invalid_url_icon.setPixmap(
            render_svg_pixmap("alert_triangle", theme.warning_text, size=15)
        )
        self._drop_hint_icon.setPixmap(render_svg_pixmap("upload", theme.text_muted, size=14))

        self._refresh_segmented_icons()
        self._refresh_primary_btn_icon()
        self._refresh_theme_toggle_button()

        # Propagate theme to custom controls and child panels
        self._lang_combo.set_theme(theme)
        self._res_combo.set_theme(theme)
        self._keep_downloaded_cb.set_theme(theme)
        self._overlay_cb.set_theme(theme)
        self._history_panel.set_theme(theme)
        self._segments_panel.set_theme(theme)

        if persist:
            self._persist_current_settings()

    def _refresh_theme_toggle_button(self) -> None:
        label = (
            self._tr.t("theme.to_light")
            if self._theme.is_dark
            else self._tr.t("theme.to_dark")
        )
        self._theme_toggle_btn.update_appearance(
            self._theme,
            label=label,
            tooltip=self._tr.t("theme.tooltip"),
        )

    def _refresh_segmented_icons(self) -> None:
        t = self._theme
        local_color = t.accent_text if self._radio_local.isChecked() else t.text_muted
        url_color = t.accent_text if self._radio_url.isChecked() else t.text_muted
        self._radio_local.setIcon(svg_icon("film", local_color, size=14))
        self._radio_url.setIcon(svg_icon("link", url_color, size=14))

        concat_color = t.accent_text if self._radio_concat.isChecked() else t.text_muted
        sep_color = t.accent_text if self._radio_separate.isChecked() else t.text_muted
        self._radio_concat.setIcon(svg_icon("merge", concat_color, size=14))
        self._radio_separate.setIcon(svg_icon("split", sep_color, size=14))

    def _refresh_primary_btn_icon(self) -> None:
        t = self._theme
        color = t.cta_fg if self._process_btn.isEnabled() else t.cta_disabled_fg
        self._process_btn.setIcon(svg_icon("scissors", color, size=16, stroke_width=2.1))

    # --- Settings & i18n ---

    def _apply_initial_settings(self) -> None:
        # Language combo
        lang_idx = self._lang_combo.findData(self._settings.language)
        if lang_idx >= 0:
            self._lang_combo.blockSignals(True)
            self._lang_combo.setCurrentIndex(lang_idx)
            self._lang_combo.blockSignals(False)

        # Resolution combo (default 720)
        res_idx = self._res_combo.findData(self._settings.default_resolution)
        if res_idx >= 0:
            self._res_combo.setCurrentIndex(res_idx)
        else:
            idx_720 = self._res_combo.findData(720)
            if idx_720 >= 0:
                self._res_combo.setCurrentIndex(idx_720)

        self._overlay_cb.setChecked(self._settings.show_title_overlay)
        self._keep_downloaded_cb.setChecked(self._settings.keep_downloaded_source)
        if self._settings.export_mode == ExportMode.SEPARATE.value:
            self._radio_separate.setChecked(True)
        else:
            self._radio_concat.setChecked(True)

        out_dir = self._settings.last_output_dir or str(get_default_output_dir())
        self._output_dir_edit.setText(out_dir)

    def _persist_current_settings(self) -> None:
        self._settings.language = self._tr.language
        self._settings.theme = self._theme.name
        self._settings.last_output_dir = self._output_dir_edit.text().strip()
        self._settings.default_resolution = int(self._res_combo.currentData() or 0)
        self._settings.show_title_overlay = self._overlay_cb.isChecked()
        self._settings.keep_downloaded_source = self._keep_downloaded_cb.isChecked()
        self._settings.export_mode = (
            ExportMode.SEPARATE.value
            if self._radio_separate.isChecked()
            else ExportMode.CONCAT.value
        )
        save_settings(self._settings)

    def retranslate(self) -> None:
        self.setWindowTitle(self._tr.t("app.title"))
        self._app_title.setText(self._tr.t("app.title"))
        self._app_subtitle.setText(self._tr.t("app.subtitle"))
        self._lang_combo.setToolTip(self._tr.t("lang.label"))
        self._refresh_theme_toggle_button()

        src_num, src_title = split_step_title(self._tr.t("source.section"))
        self._source_step_badge.setText(src_num or "1")
        self._source_step_badge.setVisible(src_num is not None)
        self._source_section_label.setText(src_title)

        self._radio_local.setText(self._tr.t("source.mode_local"))
        self._radio_url.setText(self._tr.t("source.mode_url"))
        self._local_path_edit.setPlaceholderText(self._tr.t("source.local_placeholder"))
        self._browse_video_btn.setText(self._tr.t("source.browse"))
        self._browse_video_btn.setToolTip(f"{self._tr.t('source.browse')} (Ctrl+O)")
        self._missing_file_banner.setText(self._tr.t("history.missing_file_warning"))
        self._invalid_url_banner.setText(self._tr.t("error.invalid_url"))
        self._url_edit.setPlaceholderText(self._tr.t("source.url_placeholder"))
        self._res_label.setText(self._tr.t("source.resolution_label"))
        self._keep_downloaded_cb.setText(self._tr.t("source.keep_downloaded"))

        for i in range(self._res_combo.count()):
            res_val = int(self._res_combo.itemData(i))
            label = self._tr.t("source.resolution_best") if res_val == 0 else f"{res_val}p"
            self._res_combo.setItemText(i, label)

        exp_num, exp_title = split_step_title(self._tr.t("export.section"))
        self._export_step_badge.setText(exp_num or "3")
        self._export_step_badge.setVisible(exp_num is not None)
        self._export_section_label.setText(exp_title)

        self._radio_concat.setText(self._tr.t("export.mode_concat"))
        self._radio_separate.setText(self._tr.t("export.mode_separate"))
        self._overlay_cb.setText(self._tr.t("export.overlay_checkbox"))
        self._output_dir_label.setText(self._tr.t("export.output_dir_label"))
        self._output_dir_edit.setPlaceholderText(self._tr.t("export.output_dir_placeholder"))
        self._choose_dir_btn.setText(self._tr.t("export.choose_dir"))
        self._output_name_label.setText(self._tr.t("export.output_name_label"))
        self._update_output_name_placeholder()
        self._drop_hint_label.setText(self._tr.t("source.drop_hint"))
        self._process_btn.setText(self._tr.t("export.process_btn"))
        self._process_btn.setToolTip(f"{self._tr.t('export.process_btn')} (Ctrl+Enter)")

        self._history_panel.retranslate()
        self._segments_panel.retranslate()

    def _on_language_changed(self, _index: int) -> None:
        code = str(self._lang_combo.currentData() or "es")
        self._tr.set_language(code)
        self.retranslate()
        self._persist_current_settings()

    def _update_source_mode_visibility(self) -> None:
        is_local = self._radio_local.isChecked()
        self._local_container.setVisible(is_local)
        self._url_container.setVisible(not is_local)
        self._refresh_segmented_icons()
        if not is_local:
            self._missing_file_frame.setVisible(False)
            self._check_url_format_live()
        else:
            self._invalid_url_frame.setVisible(False)
            self._check_missing_local_file()
        self._update_output_name_placeholder()

    def _check_missing_local_file(self) -> None:
        self._update_output_name_placeholder()
        if not self._radio_local.isChecked():
            self._missing_file_frame.setVisible(False)
            return
        path_text = self._local_path_edit.text().strip()
        if path_text and not Path(path_text).is_file():
            self._missing_file_frame.setVisible(True)
        else:
            self._missing_file_frame.setVisible(False)

    def _check_url_format_live(self) -> None:
        if self._radio_local.isChecked():
            self._invalid_url_frame.setVisible(False)
            return
        url_text = self._url_edit.text().strip()
        self._invalid_url_frame.setVisible(bool(url_text) and not validate_url(url_text))

    def _update_output_name_placeholder(self) -> None:
        base_ph = self._tr.t("export.output_name_placeholder")
        if self._radio_local.isChecked():
            path_text = self._local_path_edit.text().strip()
            if path_text:
                stem = Path(path_text).stem
                if stem:
                    self._output_name_edit.setPlaceholderText(f"{stem}  ·  {base_ph}")
                    return
        self._output_name_edit.setPlaceholderText(base_ph)

    def _on_browse_video(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            self._tr.t("source.file_dialog_title"),
            "",
            self._tr.t("source.file_dialog_filter"),
        )
        if file_path:
            self._local_path_edit.setText(file_path)

    def _on_choose_output_dir(self) -> None:
        current = self._output_dir_edit.text().strip() or str(get_default_output_dir())
        folder = QFileDialog.getExistingDirectory(
            self,
            self._tr.t("export.dir_dialog_title"),
            current,
        )
        if folder:
            self._output_dir_edit.setText(folder)

    def _on_segments_validation_changed(self, valid_count: int, error_count: int) -> None:
        self._process_btn.setEnabled(valid_count > 0 and error_count == 0)
        self._refresh_primary_btn_icon()

    # --- History ---

    def _reload_history(self) -> None:
        entries = self._history_store.list_entries()
        self._history_panel.set_entries(entries, active_id=self._active_history_id)

    def _reset_workspace(self) -> None:
        self._active_history_id = None
        self._history_panel.clear_selection()
        self._radio_local.setChecked(True)
        self._local_path_edit.clear()
        self._url_edit.clear()
        self._output_name_edit.clear()
        self._segments_panel.set_raw_text("")
        self._missing_file_frame.setVisible(False)
        self._invalid_url_frame.setVisible(False)
        self._update_output_name_placeholder()

    def _load_history_entry(self, entry: HistoryEntry) -> None:
        self._active_history_id = entry.id
        if entry.source_type == SourceType.LOCAL:
            self._radio_local.setChecked(True)
            self._local_path_edit.setText(entry.source_value)
            self._url_edit.clear()
            self._check_missing_local_file()
        else:
            self._radio_url.setChecked(True)
            self._url_edit.setText(entry.source_value)
            self._local_path_edit.clear()
            res_idx = self._res_combo.findData(entry.download_resolution)
            if res_idx >= 0:
                self._res_combo.setCurrentIndex(res_idx)
            self._keep_downloaded_cb.setChecked(entry.keep_downloaded_source)

        self._segments_panel.set_raw_text(entry.raw_text)

        if entry.export_mode == ExportMode.SEPARATE:
            self._radio_separate.setChecked(True)
        else:
            self._radio_concat.setChecked(True)
        self._overlay_cb.setChecked(entry.show_title_overlay)
        if entry.output_dir:
            self._output_dir_edit.setText(entry.output_dir)
        self._output_name_edit.setText(entry.name)

    def _delete_history_entry(self, entry_id: str) -> None:
        self._history_store.delete_entry(entry_id)
        if self._active_history_id == entry_id:
            self._active_history_id = None
        self._reload_history()

    def _save_session_to_history(self, source: VideoSource, options: ExportOptions) -> None:
        segments = self._segments_panel.get_valid_segments()
        if options.output_name.strip():
            session_name = options.output_name.strip()
        elif source.source_type == SourceType.LOCAL:
            session_name = Path(source.value).stem
        else:
            session_name = source.value[:50]

        entry = HistoryEntry(
            id=self._active_history_id or "",
            name=session_name,
            source_type=source.source_type,
            source_value=source.value,
            raw_text=self._segments_panel.get_raw_text(),
            segments=segments,
            export_mode=options.mode,
            show_title_overlay=options.show_title_overlay,
            download_resolution=source.download_resolution,
            keep_downloaded_source=source.keep_downloaded_source,
            output_dir=str(options.output_dir),
            created_at="",
            updated_at="",
        )
        saved = self._history_store.save_entry(entry)
        self._active_history_id = saved.id
        self._reload_history()

    # --- Processing ---

    def _on_process_clicked(self) -> None:
        if not self._processor.is_available():
            QMessageBox.critical(
                self,
                self._tr.t("error.title"),
                self._tr.t("error.ffmpeg_missing", path=str(self._processor.ffmpeg_path)),
            )
            return

        # Validate source
        if self._radio_local.isChecked():
            local_path = self._local_path_edit.text().strip()
            if not local_path:
                self._show_validation_error("error.missing_source")
                return
            if not Path(local_path).is_file():
                self._show_validation_error("error.file_not_found", path=local_path)
                return
            source = VideoSource(SourceType.LOCAL, local_path)
        else:
            url = self._url_edit.text().strip()
            if not url:
                self._show_validation_error("error.missing_source")
                return
            if not validate_url(url):
                self._show_validation_error("error.invalid_url")
                return
            source = VideoSource(
                SourceType.URL,
                url,
                download_resolution=int(self._res_combo.currentData() or 0),
                keep_downloaded_source=self._keep_downloaded_cb.isChecked(),
            )

        # Validate segments
        if self._segments_panel.has_errors():
            self._show_validation_error(
                "error.segments_have_errors", count=self._segments_panel.error_count()
            )
            return
        segments = self._segments_panel.get_valid_segments()
        if not segments:
            self._show_validation_error("error.no_segments")
            return

        # Validate output directory
        out_dir_text = self._output_dir_edit.text().strip()
        if not out_dir_text:
            self._show_validation_error("error.missing_output_dir")
            return

        mode = ExportMode.SEPARATE if self._radio_separate.isChecked() else ExportMode.CONCAT
        options = ExportOptions(
            mode=mode,
            output_dir=Path(out_dir_text),
            output_name=self._output_name_edit.text().strip(),
            show_title_overlay=self._overlay_cb.isChecked(),
            overlay_duration_seconds=3.0,
        )

        self._persist_current_settings()
        self._save_session_to_history(source, options)
        self._start_worker(source, segments, options)

    def _show_validation_error(self, key: str, **kwargs) -> None:
        QMessageBox.warning(
            self,
            self._tr.t("error.validation_title"),
            self._tr.t(key, **kwargs),
        )

    def _start_worker(self, source: VideoSource, segments, options: ExportOptions) -> None:
        self._job_started_at = time.monotonic()
        self._active_cancel_token = CancelToken()
        self._progress_dialog = ProgressDialog(self._tr, parent=self, theme=self._theme)
        self._progress_dialog.cancel_requested.connect(self._active_cancel_token.cancel)

        self._active_thread = QThread(self)
        self._active_worker = ProcessingWorker(
            self._runner, source, segments, options, self._active_cancel_token
        )
        self._active_worker.moveToThread(self._active_thread)

        self._active_thread.started.connect(self._active_worker.run)
        self._active_worker.progress_changed.connect(self._on_worker_progress)
        self._active_worker.finished.connect(self._on_worker_finished)
        self._active_worker.duration_error.connect(self._on_worker_duration_error)
        self._active_worker.download_failed.connect(self._on_worker_download_failed)
        self._active_worker.cancelled.connect(self._on_worker_cancelled)
        self._active_worker.failed.connect(self._on_worker_failed)

        self._active_thread.start()
        self._progress_dialog.show()

    def _cleanup_worker(self) -> None:
        if self._progress_dialog:
            self._progress_dialog.close()
            self._progress_dialog.deleteLater()
            self._progress_dialog = None
        if self._active_thread:
            self._active_thread.quit()
            self._active_thread.wait(5000)
            self._active_thread.deleteLater()
            self._active_thread = None
        if self._active_worker:
            self._active_worker.deleteLater()
            self._active_worker = None
        self._active_cancel_token = None

    def _on_worker_progress(self, progress: JobProgress) -> None:
        if self._progress_dialog:
            self._progress_dialog.update_progress(progress)

    def _on_worker_finished(self, result: JobResult) -> None:
        if self._progress_dialog is not None:
            elapsed_sec = self._progress_dialog.elapsed_seconds
        elif self._job_started_at > 0:
            elapsed_sec = max(0.0, time.monotonic() - self._job_started_at)
        else:
            elapsed_sec = 0.0
        self._cleanup_worker()
        self._show_result_dialog(result, elapsed_seconds=elapsed_sec)

    def _on_worker_duration_error(self, issues: list[ValidationIssue]) -> None:
        self._cleanup_worker()
        self._segments_panel.set_duration_issues(issues)
        QMessageBox.warning(
            self,
            self._tr.t("error.validation_title"),
            self._tr.t("error.segments_have_errors", count=len(issues)),
        )

    def _on_worker_cancelled(self) -> None:
        self._cleanup_worker()
        QMessageBox.information(
            self,
            self._tr.t("app.title"),
            self._tr.t("error.cancelled"),
        )

    def _on_worker_download_failed(self, error_code: str, detail: str) -> None:
        self._cleanup_worker()
        key_map = {
            "NO_INTERNET": "error.no_internet",
            "CONNECTION_LOST": "error.connection_lost",
            "VIDEO_UNAVAILABLE": "error.video_unavailable",
        }
        key = key_map.get(error_code)
        if key:
            QMessageBox.warning(
                self,
                self._tr.t("error.title"),
                self._tr.t(key),
            )
        else:
            QMessageBox.critical(
                self,
                self._tr.t("error.title"),
                self._tr.t("error.unexpected", detail=detail),
            )

    def _on_worker_failed(self, detail: str) -> None:
        self._cleanup_worker()
        QMessageBox.critical(
            self,
            self._tr.t("error.title"),
            self._tr.t("error.unexpected", detail=detail),
        )

    def _build_result_dialog(self, result: JobResult, elapsed_seconds: float = 0.0) -> QDialog:
        dlg = QDialog(self)
        dlg.setWindowTitle(self._tr.t("result.title"))
        dlg.setMinimumWidth(500)
        apply_windows_titlebar_theme(dlg, self._theme.is_dark)

        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(13)

        dur_str = format_timestamp(result.total_duration_seconds)
        is_single_video = len(result.output_files) == 1
        if is_single_video and self._radio_concat.isChecked():
            body = self._tr.t("result.body_concat", count=result.clips_count, duration=dur_str)
            path_display = str(result.output_files[0])
            highlight = result.output_files[0]
        elif is_single_video:
            body = self._tr.t("result.body_separate", count=result.clips_count, duration=dur_str)
            path_display = str(result.output_files[0])
            highlight = result.output_files[0]
        else:
            body = self._tr.t("result.body_separate", count=result.clips_count, duration=dur_str)
            path_display = str(result.output_dir)
            highlight = None

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        ok_icon = QLabel()
        ok_icon.setFixedSize(24, 24)
        ok_icon.setPixmap(render_svg_pixmap("check_circle", self._theme.success_text, size=24))
        msg_label = QLabel(body)
        msg_label.setObjectName("ResultSuccessTitle")
        msg_label.setWordWrap(True)
        title_row.addWidget(ok_icon)
        title_row.addWidget(msg_label, stretch=1)

        # Elapsed processing/download time row
        elapsed_row = QHBoxLayout()
        elapsed_row.setContentsMargins(34, 0, 0, 2)
        elapsed_row.setSpacing(6)
        clock_icon = QLabel()
        clock_icon.setFixedSize(14, 14)
        clock_icon.setPixmap(render_svg_pixmap("clock", self._theme.text_muted, size=14))
        elapsed_str = format_elapsed_time(elapsed_seconds)
        elapsed_label = QLabel(self._tr.t("result.elapsed", elapsed=elapsed_str))
        elapsed_label.setObjectName("ResultElapsedLabel")
        elapsed_label.setProperty("class", "MutedLabel")
        elapsed_row.addWidget(clock_icon)
        elapsed_row.addWidget(elapsed_label)
        elapsed_row.addStretch()

        path_box = QFrame()
        path_box.setObjectName("ResultPathBox")
        path_layout = QVBoxLayout(path_box)
        path_layout.setContentsMargins(12, 10, 12, 10)
        path_label = QLabel(self._tr.t("result.path_label", path=path_display))
        path_label.setObjectName("ResultPathLabel")
        path_label.setWordWrap(True)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_layout.addWidget(path_label)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        close_btn = QPushButton(self._tr.t("result.close"))
        close_btn.setObjectName("ResultCloseButton")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(dlg.accept)
        btn_row.addWidget(close_btn)

        open_btn = QPushButton(self._tr.t("result.open_folder"))
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_btn.setIconSize(QSize(15, 15))
        open_btn.clicked.connect(lambda: _open_folder_in_explorer(result.output_dir, highlight))

        if is_single_video:
            single_file = result.output_files[0]
            open_btn.setIcon(svg_icon("external_link", self._theme.text_secondary, size=15))
            btn_row.addWidget(open_btn)

            play_btn = QPushButton(self._tr.t("result.play_video"))
            play_btn.setObjectName("PrimaryButton")
            play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            play_btn.setIcon(svg_icon("play", self._theme.cta_fg, size=15))
            play_btn.setIconSize(QSize(15, 15))
            play_btn.setDefault(True)
            play_btn.clicked.connect(lambda: _play_video_file(single_file))
            btn_row.addWidget(play_btn)
            play_btn.setFocus()
        else:
            open_btn.setObjectName("PrimaryButton")
            open_btn.setIcon(svg_icon("external_link", self._theme.cta_fg, size=15))
            open_btn.setDefault(True)
            btn_row.addWidget(open_btn)
            open_btn.setFocus()

        layout.addLayout(title_row)
        layout.addLayout(elapsed_row)
        layout.addWidget(path_box)
        layout.addLayout(btn_row)
        return dlg

    def _show_result_dialog(self, result: JobResult, elapsed_seconds: float = 0.0) -> None:
        dlg = self._build_result_dialog(result, elapsed_seconds=elapsed_seconds)
        dlg.exec()

    # --- Drag & Drop ---

    def _set_drag_active(self, active: bool) -> None:
        self._workspace_canvas.setProperty("dragActive", active)
        self._workspace_canvas.style().unpolish(self._workspace_canvas)
        self._workspace_canvas.style().polish(self._workspace_canvas)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            self._set_drag_active(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag_active(False)
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            suffix = path.suffix.lower()
            if suffix in _VIDEO_EXTENSIONS and path.is_file():
                self._radio_local.setChecked(True)
                self._local_path_edit.setText(str(path))
            elif suffix in _TEXT_EXTENSIONS and path.is_file():
                self._segments_panel.load_txt_file(path)

    def closeEvent(self, event) -> None:
        if self._active_cancel_token:
            self._active_cancel_token.cancel()
        self._cleanup_worker()
        self._persist_current_settings()
        super().closeEvent(event)
