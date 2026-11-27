"""Dynamic 2026 desktop stylesheet generator for VideoCutter (Light & Dark themes)."""

from __future__ import annotations

from videocutter.ui.theme import ThemePalette, get_theme


def build_stylesheet(theme_name: str = "light") -> str:
    """Build complete Qt stylesheet for the requested theme ('light' or 'dark')."""
    t: ThemePalette = get_theme(theme_name)

    return f"""
/* ===== Global Base ===== */
QMainWindow, QDialog {{
    background-color: {t.bg_canvas};
    color: {t.text_primary};
    font-family: "Segoe UI Variable", "Segoe UI", "Inter", Arial, sans-serif;
    font-size: 13px;
}}

QWidget {{
    color: {t.text_primary};
    font-family: "Segoe UI Variable", "Segoe UI", "Inter", Arial, sans-serif;
}}

QScrollArea {{
    background-color: {t.bg_canvas};
    border: none;
}}

QWidget#WorkspaceCanvas {{
    background-color: {t.bg_canvas};
}}

QWidget#WorkspaceCanvas[dragActive="true"] {{
    background-color: {t.accent_soft};
}}

QToolTip {{
    background-color: {t.bg_surface};
    color: {t.text_primary};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 12px;
}}

/* ===== Top Header Bar ===== */
QFrame#HeaderBar {{
    background-color: {t.bg_header};
    border-bottom: 1px solid {t.border};
}}

QLabel#AppTitle {{
    color: {t.text_primary};
    font-size: 17px;
    font-weight: 700;
    letter-spacing: -0.2px;
}}

QFrame#HeaderDivider {{
    background-color: {t.border_strong};
    max-width: 1px;
    min-width: 1px;
}}

QLabel#AppSubtitle {{
    color: {t.text_muted};
    font-size: 12.5px;
    font-weight: 400;
}}

QPushButton#ThemeToggleButton {{
    background-color: {t.bg_surface_alt};
    color: {t.text_primary};
    border: 1px solid {t.border};
    border-radius: 16px;
    padding: 5px 13px 5px 11px;
    font-size: 12px;
    font-weight: 600;
    min-height: 22px;
}}

QPushButton#ThemeToggleButton:hover {{
    background-color: {t.bg_surface_hover};
    border-color: {t.border_hover};
}}

QPushButton#ThemeToggleButton:pressed {{
    background-color: {t.accent_soft};
    border-color: {t.accent};
}}

QFrame#LangPill {{
    background-color: {t.bg_surface_alt};
    border: 1px solid {t.border};
    border-radius: 16px;
}}

QFrame#LangPill:hover {{
    border-color: {t.border_hover};
}}

QComboBox#LangCombo {{
    background-color: transparent;
    color: {t.text_primary};
    border: none;
    padding: 4px 24px 4px 4px;
    min-width: 86px;
    font-size: 12px;
    font-weight: 600;
}}

QComboBox#LangCombo:focus {{
    border: none;
}}

QComboBox#LangCombo::drop-down {{
    border: none;
    width: 22px;
    background: transparent;
}}

QComboBox#LangCombo::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
}}

/* ===== History Sidebar ===== */
QFrame#HistorySidebar {{
    background-color: {t.bg_sidebar};
    border-right: 1px solid {t.border};
}}

QLabel#SidebarTitle {{
    font-size: 13.5px;
    font-weight: 700;
    color: {t.text_primary};
    letter-spacing: -0.1px;
}}

QLabel#SidebarCountBadge {{
    background-color: {t.bg_surface_alt};
    color: {t.text_muted};
    border: 1px solid {t.border};
    border-radius: 9px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 600;
}}

QListWidget#HistoryList {{
    background-color: transparent;
    border: none;
    outline: none;
}}

QListWidget#HistoryList::item {{
    background: transparent;
    border: none;
    padding: 0px;
}}

QFrame#HistoryEmptyCard {{
    background-color: {t.bg_surface_alt};
    border: 1px dashed {t.border_strong};
    border-radius: 12px;
}}

QLabel#HistoryEmptyTitle {{
    color: {t.text_secondary};
    font-size: 12.5px;
    font-weight: 600;
}}

QLabel#HistoryEmptyHint {{
    color: {t.text_muted};
    font-size: 11.5px;
}}

/* ===== Cards & Sections ===== */
QFrame.Card {{
    background-color: {t.bg_surface};
    border: 1px solid {t.border};
    border-radius: 12px;
}}

QLabel#StepBadge {{
    background-color: {t.accent_soft};
    color: {t.accent_text};
    border: 1px solid {t.accent_soft_border};
    border-radius: 11px;
    font-size: 11.5px;
    font-weight: 700;
    min-width: 22px;
    max-width: 22px;
    min-height: 22px;
    max-height: 22px;
}}

QLabel.SectionTitle {{
    font-size: 14.5px;
    font-weight: 700;
    color: {t.text_primary};
    letter-spacing: -0.15px;
}}

QLabel.FieldLabel {{
    color: {t.text_secondary};
    font-size: 12px;
    font-weight: 600;
}}

QLabel.MutedLabel {{
    color: {t.text_muted};
    font-size: 12px;
}}

/* ===== Segmented Control ===== */
QFrame.SegmentedTrack {{
    background-color: {t.segmented_track_bg};
    border: 1px solid {t.border};
    border-radius: 9px;
    padding: 2px;
}}

QPushButton.SegmentedOption {{
    background-color: transparent;
    color: {t.text_muted};
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 13px;
    font-size: 12.5px;
    font-weight: 600;
}}

QPushButton.SegmentedOption:hover {{
    color: {t.text_primary};
}}

QPushButton.SegmentedOption:checked {{
    background-color: {t.segmented_active_bg};
    color: {t.text_primary};
    border: 1px solid {t.accent_soft_border};
    font-weight: 700;
}}

QPushButton:focus {{
    border: 1.5px solid {t.accent};
}}

/* ===== Warning / Info Banners ===== */
QFrame#WarningBannerFrame {{
    background-color: {t.warning_bg};
    border: 1px solid {t.warning_border};
    border-radius: 8px;
}}

QLabel#WarningBanner {{
    background-color: transparent;
    color: {t.warning_text};
    font-size: 12px;
    font-weight: 600;
}}

/* ===== Inputs & Combos ===== */
QLineEdit, QPlainTextEdit, QComboBox {{
    background-color: {t.bg_input};
    color: {t.text_primary};
    border: 1px solid {t.border_strong};
    border-radius: 8px;
    padding: 7px 11px;
    selection-background-color: {t.accent};
    selection-color: {t.cta_fg};
}}

QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {{
    border-color: {t.border_hover};
}}

QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
    border: 1.5px solid {t.accent};
}}

QComboBox {{
    padding-right: 28px;
}}

QComboBox::drop-down {{
    border: none;
    width: 26px;
    background: transparent;
}}

QComboBox::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
}}

QComboBox QAbstractItemView {{
    background-color: {t.bg_surface};
    color: {t.text_primary};
    border: 1px solid {t.border_strong};
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: {t.accent_soft};
    selection-color: {t.accent_text};
}}

QComboBox QAbstractItemView::item {{
    padding: 6px 10px;
    border-radius: 5px;
    min-height: 22px;
}}

QPlainTextEdit#RawTimestampsEdit {{
    font-family: "Cascadia Mono", "JetBrains Mono", "Consolas", monospace;
    font-size: 12.5px;
    background-color: {t.bg_code};
    border: 1px solid {t.border};
    border-radius: 8px;
    padding: 8px 10px;
}}

QPlainTextEdit#RawTimestampsEdit:focus {{
    border: 1.5px solid {t.accent};
}}

/* ===== Buttons ===== */
QPushButton {{
    background-color: {t.bg_surface};
    color: {t.text_primary};
    border: 1px solid {t.border_strong};
    border-radius: 8px;
    padding: 7px 13px;
    font-size: 12.5px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {t.bg_surface_hover};
    border-color: {t.border_hover};
}}

QPushButton:pressed {{
    background-color: {t.bg_surface_alt};
}}

QPushButton:disabled {{
    background-color: {t.bg_surface_alt};
    color: {t.text_muted};
    border-color: {t.border};
}}

QPushButton#PrimaryButton {{
    background-color: {t.cta_bg};
    color: {t.cta_fg};
    border: none;
    border-radius: 9px;
    padding: 10px 22px;
    font-size: 13.5px;
    font-weight: 700;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {t.cta_hover};
}}

QPushButton#PrimaryButton:pressed {{
    background-color: {t.cta_pressed};
}}

QPushButton#PrimaryButton:disabled {{
    background-color: {t.cta_disabled_bg};
    color: {t.cta_disabled_fg};
}}

QPushButton#AccentSubtleButton {{
    background-color: {t.accent_soft};
    color: {t.accent_text};
    border: 1px solid {t.accent_soft_border};
    border-radius: 8px;
    padding: 5px 11px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#AccentSubtleButton:hover {{
    border-color: {t.accent};
}}

QPushButton#SmallActionButton {{
    background-color: {t.bg_surface_alt};
    color: {t.text_secondary};
    border: 1px solid {t.border};
    border-radius: 7px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#SmallActionButton:hover {{
    background-color: {t.bg_surface_hover};
    color: {t.text_primary};
    border-color: {t.border_hover};
}}

QPushButton#IconActionButton {{
    background-color: {t.bg_surface_alt};
    color: {t.text_secondary};
    border: 1px solid {t.border};
    border-radius: 7px;
    padding: 5px;
    min-width: 28px;
    max-width: 28px;
    min-height: 26px;
    max-height: 26px;
}}

QPushButton#IconActionButton:hover:enabled {{
    background-color: {t.bg_surface_hover};
    color: {t.text_primary};
    border-color: {t.border_hover};
}}

QPushButton#IconActionButton:disabled {{
    background-color: transparent;
    color: {t.text_muted};
    border-color: {t.border};
}}

QPushButton#DangerGhostButton {{
    background-color: transparent;
    color: {t.danger_text};
    border: 1px solid {t.danger_border};
    border-radius: 7px;
    padding: 5px 11px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#DangerGhostButton:hover {{
    background-color: {t.danger_hover_bg};
    border-color: {t.danger_text};
}}

QPushButton#DangerGhostButton:disabled {{
    background-color: transparent;
    color: {t.text_muted};
    border-color: {t.border};
}}

/* ===== Toolbar Divider ===== */
QFrame#ToolbarSep {{
    background-color: {t.border};
    min-width: 1px;
    max-width: 1px;
    margin: 3px 2px;
}}

/* ===== Splitter ===== */
QSplitter::handle {{
    background-color: transparent;
    width: 8px;
}}

QSplitter::handle:hover {{
    background-color: {t.accent_soft};
    border-radius: 4px;
}}

/* ===== Data Table ===== */
QTableWidget {{
    background-color: {t.bg_input};
    color: {t.text_primary};
    border: 1px solid {t.border};
    border-radius: 8px;
    gridline-color: transparent;
    outline: none;
    selection-background-color: {t.selection_bg};
    selection-color: {t.selection_fg};
}}

QTableWidget:focus {{
    border: 1.5px solid {t.accent};
}}

QTableWidget::item {{
    padding: 3px 6px;
    border-bottom: 1px solid {t.border};
}}

QTableWidget::item:selected {{
    background-color: {t.selection_bg};
    color: {t.selection_fg};
}}

QHeaderView::section {{
    background-color: {t.bg_surface_alt};
    color: {t.text_muted};
    font-weight: 700;
    font-size: 11.5px;
    padding: 6px 6px;
    border: none;
    border-bottom: 1px solid {t.border};
}}

QTableCornerButton::section {{
    background-color: {t.bg_surface_alt};
    border: none;
}}

/* ===== Summary Status Bar ===== */
QFrame#SummaryValid {{
    background-color: {t.success_bg};
    border: 1px solid {t.success_border};
    border-radius: 8px;
}}

QFrame#SummaryValid QLabel {{
    color: {t.success_text};
    font-weight: 600;
    font-size: 12px;
}}

QFrame#SummaryError {{
    background-color: {t.danger_bg};
    border: 1px solid {t.danger_border};
    border-radius: 8px;
}}

QFrame#SummaryError QLabel {{
    color: {t.danger_text};
    font-weight: 600;
    font-size: 12px;
}}

QFrame#SummaryEmpty {{
    background-color: {t.bg_surface_alt};
    border: 1px solid {t.border};
    border-radius: 8px;
}}

QFrame#SummaryEmpty QLabel {{
    color: {t.text_muted};
    font-weight: 500;
    font-size: 12px;
}}

/* ===== Progress & Result Dialogs ===== */
QProgressBar {{
    border: 1px solid {t.border};
    border-radius: 8px;
    background-color: {t.bg_surface_alt};
    text-align: center;
    min-height: 18px;
    max-height: 18px;
    font-size: 11.5px;
    font-weight: 700;
    color: {t.text_primary};
}}

QProgressBar::chunk {{
    background-color: {t.accent};
    border-radius: 7px;
}}

QLabel#DialogStageTitle {{
    font-size: 14.5px;
    font-weight: 700;
    color: {t.text_primary};
}}

QLabel#ResultSuccessTitle {{
    font-size: 14.5px;
    font-weight: 700;
    color: {t.success_text};
}}

QFrame#ResultPathBox {{
    background-color: {t.bg_surface_alt};
    border: 1px solid {t.border};
    border-radius: 8px;
}}

QLabel#ResultPathLabel {{
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
    color: {t.text_secondary};
}}

/* ===== Custom Scrollbars ===== */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px 2px 2px 2px;
}}

QScrollBar::handle:vertical {{
    background: {t.scrollbar_thumb};
    border-radius: 3px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: {t.scrollbar_thumb_hover};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
    height: 0px;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px 2px 2px 2px;
}}

QScrollBar::handle:horizontal {{
    background: {t.scrollbar_thumb};
    border-radius: 3px;
    min-width: 28px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {t.scrollbar_thumb_hover};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
    width: 0px;
}}

/* ===== Message Boxes ===== */
QMessageBox {{
    background-color: {t.bg_surface};
    color: {t.text_primary};
}}

QMessageBox QLabel {{
    color: {t.text_primary};
}}
"""


APP_STYLESHEET = build_stylesheet("light")
