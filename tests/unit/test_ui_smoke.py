"""Headless Qt smoke tests for MainWindow, i18n switching, and inline validation."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from videocutter.domain.models import JobProgress
from videocutter.i18n import Translator
from videocutter.ui.main_window import MainWindow
from videocutter.ui.widgets.progress_dialog import ProgressDialog, format_elapsed_time


def _get_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_main_window_validation_and_live_i18n(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    _get_app()

    win = MainWindow()
    try:
        # Initially empty -> Process button disabled
        assert not win._process_btn.isEnabled()

        # Enter one valid line and one malformed line -> errors highlighted, button stays disabled
        win._segments_panel.set_raw_text("00:10 - 00:25 Salida\nlinea rota")
        assert win._segments_panel.has_errors()
        assert win._segments_panel.error_count() == 1
        assert not win._process_btn.isEnabled()

        # Fix the malformed line -> Process button becomes enabled
        win._segments_panel.set_raw_text("00:10 - 00:25 Salida\n01:00 - 01:15 Gol")
        assert not win._segments_panel.has_errors()
        assert len(win._segments_panel.get_valid_segments()) == 2
        assert win._process_btn.isEnabled()

        # Live language switch ES -> EN -> IT
        en_idx = win._lang_combo.findData("en")
        win._lang_combo.setCurrentIndex(en_idx)
        assert win._process_btn.text() == "Process video"

        it_idx = win._lang_combo.findData("it")
        win._lang_combo.setCurrentIndex(it_idx)
        assert win._process_btn.text() == "Elabora video"

        es_idx = win._lang_combo.findData("es")
        win._lang_combo.setCurrentIndex(es_idx)
        assert win._process_btn.text() == "Procesar video"
    finally:
        win.close()


def test_theme_toggle_persistence_and_i18n(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    _get_app()

    win = MainWindow()
    try:
        # Starts in light mode by default; button offers switching to dark mode
        assert win.current_theme == "light"
        assert win._theme_toggle_btn.text() == "Modo noche"

        # Single click switches to dark mode and updates toggle label
        win._theme_toggle_btn.click()
        assert win.current_theme == "dark"
        assert win._theme_toggle_btn.text() == "Modo claro"

        # Switch language to English while in dark mode
        en_idx = win._lang_combo.findData("en")
        win._lang_combo.setCurrentIndex(en_idx)
        assert win._theme_toggle_btn.text() == "Light mode"

        # Switch language to Italian while in dark mode
        it_idx = win._lang_combo.findData("it")
        win._lang_combo.setCurrentIndex(it_idx)
        assert win._theme_toggle_btn.text() == "Modalità chiara"
    finally:
        win.close()

    # Re-opening MainWindow restores the persisted dark theme and language
    win2 = MainWindow()
    try:
        assert win2.current_theme == "dark"
        assert win2._theme_toggle_btn.text() == "Modalità chiara"

        # Toggle back to light mode
        win2._theme_toggle_btn.click()
        assert win2.current_theme == "light"
        assert win2._theme_toggle_btn.text() == "Modalità notte"
    finally:
        win2.close()


def test_progress_dialog_displays_elapsed_time():
    _get_app()
    assert format_elapsed_time(0) == "00:00"
    assert format_elapsed_time(65) == "01:05"
    assert format_elapsed_time(3661) == "01:01:01"

    tr = Translator("es")
    dlg = ProgressDialog(tr)
    try:
        dlg._started_at -= 95.0
        dlg.update_progress(JobProgress(stage="cutting", percent=50.0, current_clip=1, total_clips=2))
        assert "01:35" in dlg._elapsed_label.text()
        assert dlg._elapsed_timer.isActive()

        dlg.update_progress(JobProgress(stage="done", percent=100.0))
        assert not dlg._elapsed_timer.isActive()
    finally:
        dlg.close()
