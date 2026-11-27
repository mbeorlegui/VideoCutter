"""Moments/timestamps editor panel with live validation and theme-aware highlighting."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from videocutter.domain.models import ClipSegment, ParsedLine, ValidationIssue, format_timestamp
from videocutter.domain.timestamp_parser import parse_timestamps_text
from videocutter.i18n import Translator
from videocutter.ui.icons import render_svg_pixmap, svg_icon
from videocutter.ui.theme import LIGHT_THEME, ThemePalette
from videocutter.ui.widgets.controls import StepBadge, split_step_title


class _CompactPlainTextEdit(QPlainTextEdit):
    """QPlainTextEdit with a balanced sizeHint for a clean 50/50 split without outer scrollbars."""

    def sizeHint(self) -> QSize:
        return QSize(360, 125)


class _CompactTableWidget(QTableWidget):
    """QTableWidget with a balanced sizeHint and a calm empty-state watermark when 0 rows exist."""

    def __init__(self, rows: int, cols: int, parent=None) -> None:
        super().__init__(rows, cols, parent)
        self._empty_text: str = ""
        self._empty_color: str = "#64748B"

    def set_empty_placeholder(self, text: str, color: str) -> None:
        self._empty_text = text
        self._empty_color = color
        self.viewport().update()

    def sizeHint(self) -> QSize:
        return QSize(360, 125)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self.rowCount() == 0 and self._empty_text:
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QColor(self._empty_color))
            rect = QRectF(self.viewport().rect()).adjusted(20, 12, -20, -12)
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._empty_text,
            )
            painter.end()


class SegmentsPanel(QFrame):
    """Synchronized plain-text + editable table panel for video moment ranges."""

    validation_changed = Signal(int, int)  # valid_count, error_count

    def __init__(self, translator: Translator, parent=None) -> None:
        super().__init__(parent)
        self._tr = translator
        self._theme: ThemePalette = LIGHT_THEME
        self._syncing = False
        self._parsed_lines: list[ParsedLine] = []
        self._duration_issues: dict[int, ValidationIssue] = {}
        self._summary_state: str = "empty"  # "empty" | "valid" | "error"

        self.setProperty("class", "Card")

        self._mono_font = QFont("Consolas")
        self._mono_font.setStyleHint(QFont.StyleHint.Monospace)
        self._mono_font.setPixelSize(12)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(10)

        # Header + grouped toolbar
        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        self._step_badge = StepBadge("2")
        self._section_title = QLabel()
        self._section_title.setProperty("class", "SectionTitle")
        header_row.addWidget(self._step_badge)
        header_row.addWidget(self._section_title)
        header_row.addStretch()

        self._import_btn = QPushButton()
        self._import_btn.setObjectName("SmallActionButton")
        self._import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._import_btn.setIconSize(QSize(14, 14))
        self._import_btn.clicked.connect(self._on_import_txt)

        self._add_btn = QPushButton()
        self._add_btn.setObjectName("AccentSubtleButton")
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.setIconSize(QSize(13, 13))
        self._add_btn.clicked.connect(self._on_add_row)

        sep1 = QFrame()
        sep1.setObjectName("ToolbarSep")
        sep1.setFixedHeight(20)

        self._up_btn = QPushButton()
        self._up_btn.setObjectName("IconActionButton")
        self._up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._up_btn.setIconSize(QSize(14, 14))
        self._up_btn.clicked.connect(lambda: self._move_selected_row(-1))

        self._down_btn = QPushButton()
        self._down_btn.setObjectName("IconActionButton")
        self._down_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._down_btn.setIconSize(QSize(14, 14))
        self._down_btn.clicked.connect(lambda: self._move_selected_row(1))

        self._remove_btn = QPushButton()
        self._remove_btn.setObjectName("IconActionButton")
        self._remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_btn.setIconSize(QSize(14, 14))
        self._remove_btn.clicked.connect(self._on_remove_row)

        sep2 = QFrame()
        sep2.setObjectName("ToolbarSep")
        sep2.setFixedHeight(20)

        self._clear_btn = QPushButton()
        self._clear_btn.setObjectName("DangerGhostButton")
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.setIconSize(QSize(13, 13))
        self._clear_btn.clicked.connect(self._on_clear)

        for widget in (
            self._import_btn,
            self._add_btn,
            sep1,
            self._up_btn,
            self._down_btn,
            self._remove_btn,
            sep2,
            self._clear_btn,
        ):
            header_row.addWidget(widget)

        layout.addLayout(header_row)

        # Split between raw text input and structured live-validated table (50% / 50%)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(10)

        left_box = QWidget()
        left_layout = QVBoxLayout(left_box)
        left_layout.setContentsMargins(0, 0, 2, 0)
        left_layout.setSpacing(6)
        self._raw_label = QLabel()
        self._raw_label.setProperty("class", "FieldLabel")
        self._raw_edit = _CompactPlainTextEdit()
        self._raw_edit.setObjectName("RawTimestampsEdit")
        self._raw_edit.setMinimumHeight(110)
        self._raw_edit.textChanged.connect(self._on_raw_text_changed)
        self._raw_edit.cursorPositionChanged.connect(self._on_cursor_position_changed)
        left_layout.addWidget(self._raw_label)
        left_layout.addWidget(self._raw_edit)

        right_box = QWidget()
        right_layout = QVBoxLayout(right_box)
        right_layout.setContentsMargins(2, 0, 0, 0)
        right_layout.setSpacing(6)
        self._table_label = QLabel()
        self._table_label.setProperty("class", "FieldLabel")

        self._table = _CompactTableWidget(0, 6)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(33)
        self._table.setShowGrid(False)
        self._table.setAlternatingRowColors(False)
        self._table.setMinimumHeight(110)
        self._table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._table.itemChanged.connect(self._on_table_item_changed)
        self._table.itemSelectionChanged.connect(self._update_row_action_states)

        hdr = self._table.horizontalHeader()
        hdr.setHighlightSections(False)
        hdr.setStretchLastSection(False)
        hdr.setMinimumSectionSize(26)
        hdr.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self._table.setColumnWidth(5, 62)

        right_layout.addWidget(self._table_label)
        right_layout.addWidget(self._table)

        splitter.addWidget(left_box)
        splitter.addWidget(right_box)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([500, 500])

        layout.addWidget(splitter, stretch=1)

        # Iconized summary status bar
        self._summary_frame = QFrame()
        self._summary_frame.setObjectName("SummaryEmpty")
        summary_layout = QHBoxLayout(self._summary_frame)
        summary_layout.setContentsMargins(12, 8, 12, 8)
        summary_layout.setSpacing(8)

        self._summary_icon = QLabel()
        self._summary_icon.setFixedSize(16, 16)
        self._summary_label = QLabel()
        self._summary_label.setWordWrap(True)

        summary_layout.addWidget(self._summary_icon)
        summary_layout.addWidget(self._summary_label, stretch=1)
        layout.addWidget(self._summary_frame)

        self.set_theme(self._theme)
        self.retranslate()

    def _empty_table_watermark_text(self) -> str:
        return (
            f"{self._tr.t('segments.col_start')} – {self._tr.t('segments.col_end')}   ·   "
            f"{self._tr.t('segments.col_duration')}   ·   {self._tr.t('segments.col_title')}"
        )

    def set_theme(self, theme: ThemePalette) -> None:
        self._theme = theme
        self._import_btn.setIcon(svg_icon("file_text", theme.text_secondary, size=14))
        self._add_btn.setIcon(svg_icon("plus", theme.accent_text, size=13, stroke_width=2.2))
        self._table.set_empty_placeholder(
            self._empty_table_watermark_text(), theme.text_muted
        )
        self._rebuild_table_and_summary()
        self._update_row_action_states()

    def _update_row_action_states(self) -> None:
        t = self._theme
        row = self._table.currentRow()
        total = self._table.rowCount()
        has_text = bool(self._raw_edit.toPlainText().strip())

        can_up = 0 < row < total
        can_down = 0 <= row < (total - 1)
        can_remove = 0 <= row < total

        self._up_btn.setEnabled(can_up)
        self._down_btn.setEnabled(can_down)
        self._remove_btn.setEnabled(can_remove)
        self._clear_btn.setEnabled(has_text)

        self._up_btn.setIcon(
            svg_icon("arrow_up", t.text_secondary if can_up else t.text_muted, size=14)
        )
        self._down_btn.setIcon(
            svg_icon("arrow_down", t.text_secondary if can_down else t.text_muted, size=14)
        )
        self._remove_btn.setIcon(
            svg_icon("x", t.text_secondary if can_remove else t.text_muted, size=14)
        )
        self._clear_btn.setIcon(
            svg_icon("trash", t.danger_text if has_text else t.text_muted, size=13)
        )

    def retranslate(self) -> None:
        step_num, clean_title = split_step_title(self._tr.t("segments.section"))
        self._step_badge.setText(step_num or "2")
        self._step_badge.setVisible(step_num is not None)
        self._section_title.setText(clean_title)

        self._import_btn.setText(self._tr.t("segments.import_txt"))
        self._import_btn.setToolTip(f"{self._tr.t('segments.import_txt')} (Ctrl+I)")
        self._add_btn.setText(self._tr.t("segments.add_row"))
        self._up_btn.setToolTip(self._tr.t("segments.move_up"))
        self._down_btn.setToolTip(self._tr.t("segments.move_down"))
        self._remove_btn.setToolTip(self._tr.t("segments.remove_row"))
        self._clear_btn.setText(self._tr.t("segments.clear"))

        self._raw_label.setText(self._tr.t("segments.raw_label"))
        self._table_label.setText(self._tr.t("segments.table_label"))
        self._raw_edit.setPlaceholderText(self._tr.t("segments.raw_placeholder"))
        self._table.set_empty_placeholder(
            self._empty_table_watermark_text(), self._theme.text_muted
        )
        self._table.setHorizontalHeaderLabels(
            [
                self._tr.t("segments.col_order"),
                self._tr.t("segments.col_start"),
                self._tr.t("segments.col_end"),
                self._tr.t("segments.col_duration"),
                self._tr.t("segments.col_title"),
                self._tr.t("segments.col_status"),
            ]
        )
        self._rebuild_table_and_summary()

    def get_raw_text(self) -> str:
        return self._raw_edit.toPlainText()

    def set_raw_text(self, text: str) -> None:
        self._duration_issues.clear()
        self._raw_edit.setPlainText(text)

    def load_txt_file(self, path: Path) -> None:
        try:
            content = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            content = path.read_text(encoding="latin-1")
        self.set_raw_text(content)

    def get_parsed_lines(self) -> list[ParsedLine]:
        return list(self._parsed_lines)

    def get_valid_segments(self) -> list[ClipSegment]:
        return [p.segment for p in self._parsed_lines if p.is_valid and p.segment is not None]

    def has_errors(self) -> bool:
        return any(not p.is_valid for p in self._parsed_lines) or bool(self._duration_issues)

    def error_count(self) -> int:
        parse_errors = sum(1 for p in self._parsed_lines if not p.is_valid)
        return parse_errors + len(self._duration_issues)

    def set_duration_issues(self, issues: list[ValidationIssue]) -> None:
        """Mark specific valid rows that exceeded the real source video duration."""
        self._duration_issues = {
            issue.row_index: issue for issue in issues if issue.row_index is not None
        }
        self._rebuild_table_and_summary()

    def _on_raw_text_changed(self) -> None:
        if self._syncing:
            return
        self._duration_issues.clear()
        self._parsed_lines = parse_timestamps_text(self._raw_edit.toPlainText())
        self._rebuild_table_and_summary()

    def _on_cursor_position_changed(self) -> None:
        if self._syncing or self._table.rowCount() == 0:
            return
        cursor_line = self._raw_edit.textCursor().blockNumber()
        active_indices = self._active_non_empty_line_indices()
        if cursor_line in active_indices:
            target_row = active_indices.index(cursor_line)
            if 0 <= target_row < self._table.rowCount() and self._table.currentRow() != target_row:
                self._table.selectRow(target_row)

    def _rebuild_table_and_summary(self) -> None:
        self._syncing = True
        try:
            t = self._theme
            err_bg = QBrush(QColor(t.danger_bg))
            err_fg = QBrush(QColor(t.danger_text))
            ok_fg = QBrush(QColor(t.success_text))
            normal_fg = QBrush(QColor(t.text_primary))
            muted_fg = QBrush(QColor(t.text_muted))

            prev_row = self._table.currentRow()
            self._table.setRowCount(len(self._parsed_lines))
            valid_idx = 0
            valid_count = 0
            error_count = 0
            total_duration = 0.0

            for row, parsed in enumerate(self._parsed_lines):
                order_item = QTableWidgetItem(str(row + 1))
                order_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                order_item.setFlags(order_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                order_item.setFont(self._mono_font)

                duration_issue = None
                if parsed.is_valid and parsed.segment is not None:
                    duration_issue = self._duration_issues.get(valid_idx)
                    valid_idx += 1

                if parsed.is_valid and parsed.segment is not None and duration_issue is None:
                    seg = parsed.segment
                    valid_count += 1
                    total_duration += seg.duration_seconds

                    start_item = QTableWidgetItem(seg.start_formatted)
                    start_item.setFont(self._mono_font)
                    end_item = QTableWidgetItem(seg.end_formatted)
                    end_item.setFont(self._mono_font)
                    dur_item = QTableWidgetItem(seg.duration_formatted)
                    dur_item.setFont(self._mono_font)
                    dur_item.setFlags(dur_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                    title_item = QTableWidgetItem(seg.title)
                    if seg.title:
                        title_item.setToolTip(seg.title)

                    ok_label = f"✓ {self._tr.t('segments.status_ok')}"
                    status_item = QTableWidgetItem(ok_label)
                    status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    status_item.setForeground(ok_fg)
                    status_font = QFont(self.font())
                    status_font.setWeight(QFont.Weight.DemiBold)
                    status_item.setFont(status_font)

                    row_items = [order_item, start_item, end_item, dur_item, title_item, status_item]
                    for col, item in enumerate(row_items):
                        if col == 0 or col == 3:
                            item.setForeground(muted_fg)
                        elif col != 5:
                            item.setForeground(normal_fg)
                        self._table.setItem(row, col, item)
                else:
                    error_count += 1
                    if duration_issue is not None and parsed.segment is not None:
                        seg = parsed.segment
                        start_item = QTableWidgetItem(seg.start_formatted)
                        start_item.setFont(self._mono_font)
                        end_item = QTableWidgetItem(seg.end_formatted)
                        end_item.setFont(self._mono_font)
                        dur_item = QTableWidgetItem(seg.duration_formatted)
                        dur_item.setFont(self._mono_font)
                        title_item = QTableWidgetItem(seg.title)
                        err_text = self._tr.t(
                            f"parse.{duration_issue.code}", **duration_issue.params
                        )
                    else:
                        start_item = QTableWidgetItem("—")
                        end_item = QTableWidgetItem("—")
                        dur_item = QTableWidgetItem("—")
                        title_item = QTableWidgetItem(parsed.raw_text)
                        err_text = self._tr.t(
                            f"parse.{parsed.error_code or 'ERR_INVALID_FORMAT'}",
                            **parsed.error_params,
                        )

                    if title_item.text():
                        title_item.setToolTip(title_item.text())
                    dur_item.setFlags(dur_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    status_item = QTableWidgetItem(f"⚠ {err_text}")
                    status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    status_item.setToolTip(err_text)

                    row_items = [order_item, start_item, end_item, dur_item, title_item, status_item]
                    for col, item in enumerate(row_items):
                        item.setBackground(err_bg)
                        item.setForeground(err_fg)
                        self._table.setItem(row, col, item)

            # Give Title maximum space when all rows are valid; widen Status when errors exist
            self._table.setColumnWidth(5, 132 if error_count > 0 else 64)

            if self._table.rowCount() > 0:
                sel_row = prev_row if 0 <= prev_row < self._table.rowCount() else 0
                self._table.selectRow(sel_row)

            # Update summary status bar
            if not self._parsed_lines:
                self._summary_state = "empty"
                self._summary_frame.setObjectName("SummaryEmpty")
                self._summary_icon.setPixmap(render_svg_pixmap("info", t.text_muted, size=15))
                self._summary_label.setText(self._tr.t("segments.summary_empty"))
            elif error_count > 0:
                self._summary_state = "error"
                self._summary_frame.setObjectName("SummaryError")
                self._summary_icon.setPixmap(render_svg_pixmap("alert_circle", t.danger_text, size=15))
                self._summary_label.setText(
                    self._tr.t("segments.summary_errors", valid=valid_count, errors=error_count)
                )
            else:
                self._summary_state = "valid"
                self._summary_frame.setObjectName("SummaryValid")
                self._summary_icon.setPixmap(render_svg_pixmap("check_circle", t.success_text, size=15))
                self._summary_label.setText(
                    self._tr.t(
                        "segments.summary_valid",
                        valid=valid_count,
                        duration=format_timestamp(total_duration),
                    )
                )

            self._summary_frame.style().unpolish(self._summary_frame)
            self._summary_frame.style().polish(self._summary_frame)
            self._summary_label.style().unpolish(self._summary_label)
            self._summary_label.style().polish(self._summary_label)

            self._table.viewport().update()
            self._update_row_action_states()
            self.validation_changed.emit(valid_count, error_count)
        finally:
            self._syncing = False

    def _active_non_empty_line_indices(self) -> list[int]:
        """Return 0-based indices into raw_edit lines corresponding to parsed rows."""
        indices: list[int] = []
        for idx, line in enumerate(self._raw_edit.toPlainText().splitlines()):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or stripped.startswith("//"):
                continue
            indices.append(idx)
        return indices

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if self._syncing:
            return
        row = item.row()
        if row < 0 or row >= len(self._parsed_lines):
            return

        start_txt = (self._table.item(row, 1).text() if self._table.item(row, 1) else "").strip()
        end_txt = (self._table.item(row, 2).text() if self._table.item(row, 2) else "").strip()
        title_txt = (self._table.item(row, 4).text() if self._table.item(row, 4) else "").strip()

        if start_txt == "—" and end_txt == "—":
            new_line = title_txt
        else:
            new_line = f"{start_txt} - {end_txt}"
            if title_txt:
                new_line = f"{new_line} {title_txt}"

        raw_lines = self._raw_edit.toPlainText().splitlines()
        active_indices = self._active_non_empty_line_indices()
        if row < len(active_indices):
            raw_lines[active_indices[row]] = new_line
            self._duration_issues.clear()
            self._raw_edit.setPlainText("\n".join(raw_lines))

    def _on_import_txt(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            self._tr.t("segments.txt_dialog_title"),
            "",
            self._tr.t("segments.txt_dialog_filter"),
        )
        if file_path:
            self.load_txt_file(Path(file_path))

    def _on_add_row(self) -> None:
        current = self._raw_edit.toPlainText().rstrip()
        sample = "00:00 - 00:15"
        new_text = f"{current}\n{sample}" if current else sample
        self._raw_edit.setPlainText(new_text)
        last_row = self._table.rowCount() - 1
        if last_row >= 0:
            self._table.selectRow(last_row)

    def _on_remove_row(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        raw_lines = self._raw_edit.toPlainText().splitlines()
        active_indices = self._active_non_empty_line_indices()
        if row < len(active_indices):
            del raw_lines[active_indices[row]]
            self._raw_edit.setPlainText("\n".join(raw_lines))

    def _move_selected_row(self, delta: int) -> None:
        row = self._table.currentRow()
        target = row + delta
        if row < 0 or target < 0 or target >= len(self._parsed_lines):
            return
        raw_lines = self._raw_edit.toPlainText().splitlines()
        active_indices = self._active_non_empty_line_indices()
        if row < len(active_indices) and target < len(active_indices):
            i, j = active_indices[row], active_indices[target]
            raw_lines[i], raw_lines[j] = raw_lines[j], raw_lines[i]
            self._raw_edit.setPlainText("\n".join(raw_lines))
            self._table.selectRow(target)

    def _on_clear(self) -> None:
        self._duration_issues.clear()
        self._raw_edit.clear()
