"""Crisp inline SVG icon rendering system with dynamic theme tinting."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtSvg import QSvgRenderer

_SVG_PATHS: dict[str, str] = {
    "sun": (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41'
        'M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>'
    ),
    "moon": (
        '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>'
    ),
    "globe": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M3.6 9h16.8M3.6 15h16.8"/>'
        '<path d="M12 3a14 14 0 0 0 0 18M12 3a14 14 0 0 1 0 18"/>'
    ),
    "plus": (
        '<path d="M12 5v14M5 12h14"/>'
    ),
    "trash": (
        '<path d="M3 6h18"/>'
        '<path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'
        '<path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'
        '<path d="M10 11v6M14 11v6"/>'
    ),
    "folder": (
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>'
    ),
    "film": (
        '<rect x="3" y="4" width="18" height="16" rx="2.5"/>'
        '<path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>'
    ),
    "link": (
        '<path d="M10 13a5 5 0 0 0 7.54.54l2.5-2.5a5 5 0 0 0-7.07-7.07l-1.5 1.5"/>'
        '<path d="M14 11a5 5 0 0 0-7.54-.54l-2.5 2.5a5 5 0 0 0 7.07 7.07l1.5-1.5"/>'
    ),
    "file_text": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<path d="M14 2v6h6M8 13h8M8 17h6"/>'
    ),
    "arrow_up": (
        '<path d="M12 19V5M6 11l6-6 6 6"/>'
    ),
    "arrow_down": (
        '<path d="M12 5v14M6 13l6 6 6-6"/>'
    ),
    "x": (
        '<path d="M18 6L6 18M6 6l12 12"/>'
    ),
    "merge": (
        '<rect x="3" y="5" width="18" height="14" rx="2.5"/>'
        '<path d="M9 5v14M15 5v14"/>'
    ),
    "split": (
        '<rect x="3" y="5" width="7.5" height="14" rx="2"/>'
        '<rect x="13.5" y="5" width="7.5" height="14" rx="2"/>'
    ),
    "scissors": (
        '<circle cx="6" cy="6" r="3"/>'
        '<circle cx="6" cy="18" r="3"/>'
        '<path d="M20 4L8.12 15.88M14.47 14.48L20 20M8.12 8.12L12 12"/>'
    ),
    "check_circle": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M8.5 12.5l2.3 2.3 4.7-5.1"/>'
    ),
    "alert_circle": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M12 8v4.5M12 16h.01"/>'
    ),
    "alert_triangle": (
        '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
        '<path d="M12 9v4M12 17h.01"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M12 16v-4M12 8h.01"/>'
    ),
    "history": (
        '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/>'
        '<path d="M3 3v5h5"/>'
        '<path d="M12 7v5l3 2"/>'
    ),
    "upload": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<path d="M17 8l-5-5-5 5M12 3v12"/>'
    ),
    "external_link": (
        '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'
        '<path d="M15 3h6v6M10 14L21 3"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M12 7v5l3.2 2"/>'
    ),
    "play": (
        '<polygon points="6 4 20 12 6 20 6 4"/>'
    ),
}


@lru_cache(maxsize=256)
def render_svg_pixmap(
    name: str,
    color: str,
    size: int = 16,
    stroke_width: float = 1.85,
) -> QPixmap:
    """Render a named Lucide-style SVG icon to a crisp 2x HiDPI QPixmap."""
    inner = _SVG_PATHS.get(name, "")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round">{inner}</svg>'
    )
    dpr = 2
    px = QPixmap(size * dpr, size * dpr)
    px.fill(Qt.GlobalColor.transparent)
    px.setDevicePixelRatio(dpr)

    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return px


def svg_icon(
    name: str,
    color: str,
    size: int = 16,
    stroke_width: float = 1.85,
) -> QIcon:
    """Return a QIcon rendered from the inline SVG catalog."""
    return QIcon(render_svg_pixmap(name, color, size=size, stroke_width=stroke_width))


@lru_cache(maxsize=32)
def render_brand_mark(bg_color: str, fg_color: str, size: int = 34) -> QPixmap:
    """Render the VideoCutter 'Cinta en V' brand mark inside a rounded square badge."""
    dpr = 2
    px = QPixmap(size * dpr, size * dpr)
    px.fill(Qt.GlobalColor.transparent)
    px.setDevicePixelRatio(dpr)

    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Rounded square badge
    path = QPainterPath()
    radius = size * 0.26
    path.addRoundedRect(QRectF(0.5, 0.5, size - 1.0, size - 1.0), radius, radius)
    painter.fillPath(path, QColor(bg_color))

    # 'Cinta en V' monogram: 60-degree film strip arm with 2 bold sprockets + cutting blade arm
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">'
        f'<path fill="{fg_color}" fill-rule="evenodd" d="'
        f'M 24 38 H 78 L 124 117.7 L 97 164.4 L 24 38 Z '
        f'M 48 56 H 68 L 78 73.3 H 58 Z '
        f'M 72 97.6 H 92 L 102 114.9 H 82 Z"/>'
        f'<path fill="{fg_color}" d="'
        f'M 178 38 H 232 L 128 218 L 101 171.3 L 178 38 Z"/>'
        f'</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pad = size * 0.13
    # Slight downward optical nudge (+2.5%) so the pointed V vertex sits optically centred
    y_nudge = size * 0.025
    renderer.render(painter, QRectF(pad, pad + y_nudge, size - 2 * pad, size - 2 * pad))
    painter.end()
    return px


def render_window_icon(bg_color: str, fg_color: str) -> QIcon:
    """Build a multi-resolution QIcon for crisp Windows titlebar, taskbar, and Alt+Tab rendering."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(render_brand_mark(bg_color, fg_color, size=sz))
    return icon
