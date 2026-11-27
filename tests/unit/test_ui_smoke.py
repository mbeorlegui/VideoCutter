"""Headless Qt smoke tests for MainWindow, i18n switching, and inline validation."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from videocutter.domain.models import JobProgress, JobResult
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


def test_contextual_row_actions_and_live_url_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    _get_app()

    win = MainWindow()
    try:
        sp = win._segments_panel
        # Initially empty: row action buttons & clear button disabled
        assert not sp._up_btn.isEnabled()
        assert not sp._down_btn.isEnabled()
        assert not sp._remove_btn.isEnabled()
        assert not sp._clear_btn.isEnabled()

        # With 2 rows and row 0 selected: Down, Remove, Clear enabled; Up disabled
        sp.set_raw_text("00:10 - 00:25 Salida\n01:00 - 01:15 Gol")
        assert not sp._up_btn.isEnabled()
        assert sp._down_btn.isEnabled()
        assert sp._remove_btn.isEnabled()
        assert sp._clear_btn.isEnabled()

        # Select row 1: Up enabled, Down disabled
        sp._table.selectRow(1)
        assert sp._up_btn.isEnabled()
        assert not sp._down_btn.isEnabled()

        # Live URL validation banner
        win._radio_url.setChecked(True)
        win._url_edit.setText("not-a-valid-url")
        assert not win._invalid_url_frame.isHidden()
        win._url_edit.setText("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert win._invalid_url_frame.isHidden()
    finally:
        win.close()


def test_result_dialog_elapsed_time_and_single_video_play_button(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    _get_app()

    win = MainWindow()
    try:
        single_out = tmp_path / "merged.mp4"
        single_out.write_bytes(b"fake")
        single_result = JobResult(
            output_files=[single_out],
            output_dir=tmp_path,
            total_duration_seconds=75.0,
            clips_count=2,
        )
        dlg_single = win._build_result_dialog(single_result, elapsed_seconds=83.0)
        try:
            elapsed_lbl = dlg_single.findChild(QLabel, "ResultElapsedLabel")
            assert elapsed_lbl is not None
            assert "01:23" in elapsed_lbl.text()

            btn_texts = [b.text() for b in dlg_single.findChildren(QPushButton)]
            assert "Reproducir video" in btn_texts
            assert "Abrir carpeta" in btn_texts
            assert "Cerrar" in btn_texts
        finally:
            dlg_single.close()

        # Multiple output clips -> no "Reproducir video" button
        multi_result = JobResult(
            output_files=[tmp_path / "c1.mp4", tmp_path / "c2.mp4"],
            output_dir=tmp_path,
            total_duration_seconds=45.0,
            clips_count=2,
        )
        dlg_multi = win._build_result_dialog(multi_result, elapsed_seconds=19.0)
        try:
            elapsed_lbl2 = dlg_multi.findChild(QLabel, "ResultElapsedLabel")
            assert elapsed_lbl2 is not None
            assert "00:19" in elapsed_lbl2.text()

            btn_texts2 = [b.text() for b in dlg_multi.findChildren(QPushButton)]
            assert "Reproducir video" not in btn_texts2
            assert "Abrir carpeta" in btn_texts2
        finally:
            dlg_multi.close()
    finally:
        win.close()
