"""Application configuration, resource paths, and user preferences."""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

APP_NAME = "VideoCutter"
DEFAULT_LANGUAGE = "es"
DEFAULT_THEME = "light"
SUPPORTED_THEMES = ("light", "dark")
DEFAULT_RESOLUTION = 720
SUPPORTED_RESOLUTIONS = (480, 720, 1080, 0)  # 0 = best available


def get_resource_base() -> Path:
    """Return root path for bundled resources (PyInstaller or dev workspace)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    # Dev layout: <root>/src/videocutter/config.py -> <root>
    return Path(__file__).resolve().parents[2]


def get_bin_dir() -> Path:
    """Return directory where bundled ffmpeg/ffprobe binaries live."""
    return get_resource_base() / "bin"


def _resolve_binary(name: str) -> Path:
    exe_name = f"{name}.exe" if os.name == "nt" else name
    bundled = get_bin_dir() / exe_name
    if bundled.is_file():
        return bundled

    # Also check sibling bin/ next to frozen executable
    if getattr(sys, "frozen", False):
        sibling = Path(sys.executable).resolve().parent / "bin" / exe_name
        if sibling.is_file():
            return sibling

    on_path = shutil.which(name) or shutil.which(exe_name)
    if on_path:
        return Path(on_path)

    return bundled


def get_ffmpeg_path() -> Path:
    return _resolve_binary("ffmpeg")


def get_ffprobe_path() -> Path:
    return _resolve_binary("ffprobe")


def get_app_data_dir() -> Path:
    """Return persistent local application data directory."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    app_dir = base / APP_NAME
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_history_db_path() -> Path:
    return get_app_data_dir() / "history.db"


def get_settings_path() -> Path:
    return get_app_data_dir() / "settings.json"


def get_default_output_dir() -> Path:
    videos_dir = Path.home() / "Videos"
    if videos_dir.is_dir():
        return videos_dir / APP_NAME
    return Path.home() / APP_NAME


@dataclass
class AppSettings:
    language: str = DEFAULT_LANGUAGE
    theme: str = DEFAULT_THEME
    last_output_dir: str = ""
    default_resolution: int = DEFAULT_RESOLUTION
    show_title_overlay: bool = False
    keep_downloaded_source: bool = False
    export_mode: str = "concat"


def load_settings(path: Path | None = None) -> AppSettings:
    settings_path = path or get_settings_path()
    if not settings_path.is_file():
        return AppSettings(last_output_dir=str(get_default_output_dir()))
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
        defaults = asdict(AppSettings(last_output_dir=str(get_default_output_dir())))
        merged = {k: data.get(k, v) for k, v in defaults.items()}
        if merged.get("theme") not in SUPPORTED_THEMES:
            merged["theme"] = DEFAULT_THEME
        return AppSettings(**merged)
    except Exception:
        return AppSettings(last_output_dir=str(get_default_output_dir()))


def save_settings(settings: AppSettings, path: Path | None = None) -> None:
    settings_path = path or get_settings_path()
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        json.dumps(asdict(settings), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
