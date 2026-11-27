"""Left sidebar widget displaying persisted local session history."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QModelIndex, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from videocutter.domain.models import HistoryEntry, SourceType
from videocutter.i18n import Translator
from videocutter.ui.icons import render_svg_pixmap, svg_icon
from videocutter.ui.theme import LIGHT_THEME, ThemePalette

_ROLE_ID = Qt.ItemDataRole.UserRole
_ROLE_TITLE = Qt.ItemDataRole.UserRole + 1
_ROLE_SOURCE_TAG = Qt.ItemDataRole.UserRole + 2
_ROLE_META = Qt.ItemDataRole.UserRole + 3
_ROLE_IS_URL = Qt.ItemDataRole.UserRole + 4


def _format_short_date(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str).astimezone()
        return dt.strftime("%d/%m/%y %H:%M")
    except Exception:
        return iso_str[:16]


class _HistoryItemDelegate(QStyledItemDelegate):
    """Paints compact, scannable session cards with theme-aware tokens."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._theme: ThemePalette = LIGHT_THEME

    def set_theme(self, theme: ThemePalette) -> None:
        self._theme = theme

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(option.rect.width(), 68)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex,
    ) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        t = self._theme
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        card_rect = QRectF(option.rect).adjusted(2, 3, -2, -4)

        if is_selected:
            bg = QColor(t.accent_soft)
            border = QColor(t.accent)
        elif is_hovered:
            bg = QColor(t.bg_surface_hover)
            border = QColor(t.border_hover)
        else:
            bg = QColor(t.bg_surface)
            border = QColor(t.border)

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(card_rect, 10.0, 10.0)

        title = str(index.data(_ROLE_TITLE) or "")
        source_tag = str(index.data(_ROLE_SOURCE_TAG) or "")
        meta = str(index.data(_ROLE_META) or "")

        inner_left = card_rect.left() + 12.0
        inner_right = card_rect.right() - 12.0

        # Active indicator dot on selected item
        if is_selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t.accent))
            painter.drawEllipse(QRectF(inner_left, card_rect.top() + 14.0, 7.0, 7.0))
            title_left = inner_left + 13.0
        else:
            title_left = inner_left

        # Line 1: Session title
        title_font = QFont(option.font)
        title_font.setPixelSize(13)
        title_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(QColor(t.text_primary))

        title_width = max(20.0, inner_right - title_left)
        elided_title = QFontMetrics(title_font).elidedText(
            title, Qt.TextElideMode.ElideRight, int(title_width)
        )
        painter.drawText(
            QRectF(title_left, card_rect.top() + 8.0, title_width, 20.0),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided_title,
        )

        # Line 2: Source badge pill + metadata (clips · date)
        badge_font = QFont(option.font)
        badge_font.setPixelSize(10)
        badge_font.setWeight(QFont.Weight.Bold)
        badge_fm = QFontMetrics(badge_font)
        badge_text_w = badge_fm.horizontalAdvance(source_tag)
        badge_w = badge_text_w + 12.0
        badge_h = 18.0
        badge_y = card_rect.bottom() - 26.0
        badge_rect = QRectF(inner_left, badge_y, badge_w, badge_h)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t.bg_surface if is_selected else t.bg_surface_alt))
        painter.drawRoundedRect(badge_rect, 5.0, 5.0)

        painter.setFont(badge_font)
        painter.setPen(QColor(t.accent_text if is_selected else t.text_secondary))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, source_tag)

        # Metadata text
        meta_font = QFont(option.font)
        meta_font.setPixelSize(11)
        meta_font.setWeight(QFont.Weight.Normal)
        painter.setFont(meta_font)
        painter.setPen(QColor(t.text_secondary if is_selected else t.text_muted))

        meta_left = badge_rect.right() + 7.0
        meta_width = max(10.0, inner_right - meta_left)
        elided_meta = QFontMetrics(meta_font).elidedText(
            meta, Qt.TextElideMode.ElideRight, int(meta_width)
        )
        painter.drawText(
            QRectF(meta_left, badge_y, meta_width, badge_h),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided_meta,
        )

        painter.restore()


class HistoryPanel(QFrame):
    entry_selected = Signal(object)  # HistoryEntry
    entry_deleted = Signal(str)  # entry_id
    new_session_requested = Signal()

    def __init__(self, translator: Translator, parent=None) -> None:
        super().__init__(parent)
        self._tr = translator
        self._theme: ThemePalette = LIGHT_THEME
        self._entries: list[HistoryEntry] = []
        self._active_id: str | None = None

        self.setObjectName("HistorySidebar")
        self.setMinimumWidth(252)
        self.setMaximumWidth(296)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 16, 14, 14)
        layout.setSpacing(12)

        # Header row: title + count badge + New button
        header = QHBoxLayout()
        header.setSpacing(6)
        self._title_label = QLabel()
        self._title_label.setObjectName("SidebarTitle")
        self._count_badge = QLabel("0")
        self._count_badge.setObjectName("SidebarCountBadge")
        self._count_badge.setVisible(False)

        self._new_btn = QPushButton()
        self._new_btn.setObjectName("AccentSubtleButton")
        self._new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._new_btn.setIconSize(QSize(13, 13))
        self._new_btn.clicked.connect(self.new_session_requested.emit)

        header.addWidget(self._title_label)
        header.addWidget(self._count_badge)
        header.addStretch()
        header.addWidget(self._new_btn)

        # Empty state container (compact card anchored calmly at top)
        self._empty_container = QWidget()
        empty_outer = QVBoxLayout(self._empty_container)
        empty_outer.setContentsMargins(0, 4, 0, 0)
        empty_outer.setSpacing(0)

        self._empty_card = QFrame()
        self._empty_card.setObjectName("HistoryEmptyCard")
        empty_layout = QVBoxLayout(self._empty_card)
        empty_layout.setContentsMargins(16, 24, 16, 24)
        empty_layout.setSpacing(8)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._empty_icon = QLabel()
        self._empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label = QLabel()
        self._empty_label.setObjectName("HistoryEmptyTitle")
        self._empty_label.setWordWrap(True)
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_hint = QLabel()
        self._empty_hint.setObjectName("HistoryEmptyHint")
        self._empty_hint.setWordWrap(True)
        self._empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        empty_layout.addWidget(self._empty_icon)
        empty_layout.addWidget(self._empty_label)
        empty_layout.addWidget(self._empty_hint)

        empty_outer.addWidget(self._empty_card)
        empty_outer.addStretch()

        # Session list
        self._delegate = _HistoryItemDelegate(self)
        self._list = QListWidget()
        self._list.setObjectName("HistoryList")
        self._list.setItemDelegate(self._delegate)
        self._list.setMouseTracking(True)
        self._list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setSpacing(2)
        self._list.itemClicked.connect(self._on_item_clicked)

        # Delete action
        self._delete_btn = QPushButton()
        self._delete_btn.setObjectName("DangerGhostButton")
        self._delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._delete_btn.setIconSize(QSize(14, 14))
        self._delete_btn.setEnabled(False)
        self._delete_btn.clicked.connect(self._on_delete_clicked)

        layout.addLayout(header)
        layout.addWidget(self._empty_container, stretch=1)
        layout.addWidget(self._list, stretch=1)
        layout.addWidget(self._delete_btn)

        self.set_theme(self._theme)
        self.retranslate()

    def set_theme(self, theme: ThemePalette) -> None:
        self._theme = theme
        self._delegate.set_theme(theme)
        self._new_btn.setIcon(svg_icon("plus", theme.accent_text, size=13, stroke_width=2.2))
        self._empty_icon.setPixmap(render_svg_pixmap("history", theme.text_muted, size=26, stroke_width=1.6))
        self._refresh_delete_icon()
        self._list.viewport().update()

    def _refresh_delete_icon(self) -> None:
        color = self._theme.danger_text if self._delete_btn.isEnabled() else self._theme.text_muted
        self._delete_btn.setIcon(svg_icon("trash", color, size=14))

    def retranslate(self) -> None:
        self._title_label.setText(self._tr.t("history.title"))
        self._new_btn.setText(self._tr.t("history.new"))
        self._new_btn.setToolTip(f"{self._tr.t('history.new')} (Ctrl+N)")
        self._empty_label.setText(self._tr.t("history.empty"))
        self._empty_hint.setText(self._tr.t("history.empty_hint"))
        self._delete_btn.setText(self._tr.t("history.delete"))
        self._render_entries()

    def set_entries(self, entries: list[HistoryEntry], active_id: str | None = None) -> None:
        self._entries = list(entries)
        self._active_id = active_id
        self._render_entries()

    def clear_selection(self) -> None:
        self._active_id = None
        self._list.clearSelection()
        self._delete_btn.setEnabled(False)
        self._refresh_delete_icon()

    def _render_entries(self) -> None:
        self._list.clear()
        count = len(self._entries)
        has_items = count > 0
        self._empty_container.setVisible(not has_items)
        self._list.setVisible(has_items)
        self._count_badge.setVisible(has_items)
        self._count_badge.setText(str(count))

        selected_row = -1
        for idx, entry in enumerate(self._entries):
            source_tag = (
                self._tr.t("history.source_local")
                if entry.source_type == SourceType.LOCAL
                else self._tr.t("history.source_url")
            )
            clips_tag = self._tr.t("history.clips_count", count=len(entry.segments))
            date_str = _format_short_date(entry.updated_at)

            item = QListWidgetItem()
            item.setData(_ROLE_ID, entry.id)
            item.setData(_ROLE_TITLE, entry.name)
            item.setData(_ROLE_SOURCE_TAG, source_tag)
            item.setData(_ROLE_META, f"{clips_tag} · {date_str}")
            item.setData(_ROLE_IS_URL, entry.source_type == SourceType.URL)
            item.setToolTip(entry.source_value)
            self._list.addItem(item)
            if self._active_id and entry.id == self._active_id:
                selected_row = idx

        if selected_row >= 0:
            self._list.setCurrentRow(selected_row)
            self._delete_btn.setEnabled(True)
        else:
            self._delete_btn.setEnabled(False)
        self._refresh_delete_icon()

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        entry_id = item.data(_ROLE_ID)
        self._active_id = entry_id
        self._delete_btn.setEnabled(True)
        self._refresh_delete_icon()
        for entry in self._entries:
            if entry.id == entry_id:
                self.entry_selected.emit(entry)
                return

    def _on_delete_clicked(self) -> None:
        item = self._list.currentItem()
        if not item:
            return
        entry_id = item.data(_ROLE_ID)
        entry = next((e for e in self._entries if e.id == entry_id), None)
        if not entry:
            return

        reply = QMessageBox.question(
            self,
            self._tr.t("history.clear_confirm_title"),
            self._tr.t("history.clear_confirm_body", name=entry.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._active_id = None
            self.entry_deleted.emit(entry.id)
