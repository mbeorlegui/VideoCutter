"""Application entry point for VideoCutter."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from videocutter.config import APP_NAME, load_settings
from videocutter.ui.icons import render_window_icon
from videocutter.ui.main_window import MainWindow
from videocutter.ui.styles import build_stylesheet
from videocutter.ui.theme import get_theme


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    settings = load_settings()
    theme = get_theme(settings.theme)
    app.setStyleSheet(build_stylesheet(theme.name))
    app.setWindowIcon(render_window_icon(theme.cta_bg, theme.cta_fg))

    window = MainWindow()
    window.showNormal()
    window.raise_()
    window.activateWindow()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
