# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for VideoCutter (Windows x64 onedir bundle)."""

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
SRC = ROOT / "src"
BIN_DIR = ROOT / "bin"

datas = [
    (str(SRC / "videocutter" / "i18n" / "locales"), "videocutter/i18n/locales"),
]

binaries = []
for exe_name in ("ffmpeg.exe", "ffprobe.exe"):
    exe_path = BIN_DIR / exe_name
    if exe_path.is_file():
        binaries.append((str(exe_path), "bin"))

# Exclude heavy unused Qt modules to keep the installer compact and fast
excludes = [
    "PySide6.QtWebEngine",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtQuick",
    "PySide6.QtQml",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtSensors",
    "PySide6.QtPositioning",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "tkinter",
]

a = Analysis(
    [str(SRC / "videocutter" / "main.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=datas,
    hiddenimports=["yt_dlp"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

ICON_PATH = ROOT / "packaging" / "videocutter.ico"

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VideoCutter",
    icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="VideoCutter",
)
