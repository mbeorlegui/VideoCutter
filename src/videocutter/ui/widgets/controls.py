"""Modern custom PySide6 controls (ToggleSwitch, StyledComboBox, ThemeToggleButton)."""

from __future__ import annotations

import re

from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QPushButton, QStyle, QStyleOptionComboBox

from videocutter.ui.icons import svg_icon
from videocutter.ui.theme import LIGHT_THEME, ThemePalette

_STEP_PREFIX_RE = re.compile(r"^(\d+)\.\s*(.+)$")


def split_step_title(title: str) -> tuple[str | None, str]:
    """Split '1. Video de origen' into ('1', 'Video de origen') for clean badge rendering."""
    match = _STEP_PREFIX_RE.match(title.strip())
    if match:
        return match.group(1), match.group(2)
    return None, title


class StepBadge(QLabel):
    """Compact circular step indicator badge (e.g. '1', '2', '3')."""

    def __init__(self, number: str = "", parent=None) -> None:
        super().__init__(number, parent)
        self.setObjectName("StepBadge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)


class ToggleSwitch(QCheckBox):
    """Modern 2026 pill toggle switch inheriting QCheckBox for full API compatibility."""

    _TRACK_W = 36
    _TRACK_H = 20
    _GAP = 10

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self._theme: ThemePalette = LIGHT_THEME
        self._thumb_pos: float = 0.0
        self._anim = QPropertyAnimation(self, b"thumbPosition", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(self._animate_toggle)

    def set_theme(self, theme: ThemePalette) -> None:
        self._theme = theme
        self.update()

    def _get_thumb_pos(self) -> float:
        return self._thumb_pos

    def _set_thumb_pos(self, val: float) -> None:
        self._thumb_pos = val
        self.update()

    thumbPosition = Property(float, _get_thumb_pos, _set_thumb_pos)

    def _animate_toggle(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._thumb_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        self._thumb_pos = 1.0 if checked else 0.0
        self.update()

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        w = self._TRACK_W + (self._GAP + text_w if text_w else 0) + 4
        h = max(self._TRACK_H + 4, fm.height() + 4)
        return QSize(w, h)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        track_y = (rect.height() - self._TRACK_H) / 2.0
        track_rect = QRectF(1.0, track_y, self._TRACK_W, self._TRACK_H)

        # Interpolate track color smoothly
        off_color = QColor(self._theme.toggle_track_off)
        on_color = QColor(self._theme.accent)
        p = self._thumb_pos
        track_color = QColor(
            int(off_color.red() + (on_color.red() - off_color.red()) * p),
            int(off_color.green() + (on_color.green() - off_color.green()) * p),
            int(off_color.blue() + (on_color.blue() - off_color.blue()) * p),
        )
        if not self.isEnabled():
            track_color.setAlpha(130)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(track_rect, self._TRACK_H / 2.0, self._TRACK_H / 2.0)

        # Keyboard focus ring
        if self.hasFocus():
            focus_pen = QPen(QColor(self._theme.accent), 1.5)
            painter.setPen(focus_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(
                track_rect.adjusted(-1.0, -1.0, 1.0, 1.0),
                self._TRACK_H / 2.0 + 1.0,
                self._TRACK_H / 2.0 + 1.0,
            )

        # Circular thumb
        margin = 3.0
        thumb_d = self._TRACK_H - 2 * margin
        travel = self._TRACK_W - self._TRACK_H
        thumb_x = 1.0 + margin + travel * p
        thumb_y = track_y + margin
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._theme.toggle_thumb))
        painter.drawEllipse(QRectF(thumb_x, thumb_y, thumb_d, thumb_d))

        # Label text
        if self.text():
            text_color = QColor(
                self._theme.text_secondary if self.isEnabled() else self._theme.text_muted
            )
            painter.setPen(text_color)
            text_rect = QRectF(
                self._TRACK_W + self._GAP + 1.0,
                0.0,
                max(0.0, rect.width() - (self._TRACK_W + self._GAP + 1.0)),
                rect.height(),
            )
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )

        painter.end()


class StyledComboBox(QComboBox):
    """QComboBox with a crisp theme-tinted vector chevron arrow."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._theme: ThemePalette = LIGHT_THEME
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_theme(self, theme: ThemePalette) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        arrow_rect = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox,
            opt,
            QStyle.SubControl.SC_ComboBoxArrow,
            self,
        )
        cx = arrow_rect.center().x()
        cy = arrow_rect.center().y() + 0.5

        pen = QPen(QColor(self._theme.text_muted), 1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        path = QPainterPath()
        path.moveTo(QPointF(cx - 4.0, cy - 2.0))
        path.lineTo(QPointF(cx, cy + 2.2))
        path.lineTo(QPointF(cx + 4.0, cy - 2.0))
        painter.drawPath(path)
        painter.end()


class ThemeToggleButton(QPushButton):
    """One-click Light / Dark mode pill toggle button for the top header bar."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ThemeToggleButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(15, 15))
        self._theme: ThemePalette = LIGHT_THEME

    def update_appearance(self, theme: ThemePalette, label: str, tooltip: str) -> None:
        self._theme = theme
        # Show sun when in dark mode (to switch to light), moon when in light mode (to switch to dark)
        icon_name = "sun" if theme.is_dark else "moon"
        icon_color = "#FBBF24" if theme.is_dark else theme.text_secondary
        self.setIcon(svg_icon(icon_name, icon_color, size=15))
        self.setText(label)
        self.setToolTip(tooltip)
