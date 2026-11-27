"""Design tokens and theme utilities for VideoCutter (Light & Dark modes)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class ThemePalette:
    name: str
    is_dark: bool

    # Surfaces
    bg_canvas: str
    bg_header: str
    bg_sidebar: str
    bg_surface: str
    bg_surface_alt: str
    bg_surface_hover: str
    bg_input: str
    bg_code: str

    # Borders
    border: str
    border_strong: str
    border_hover: str

    # Typography
    text_primary: str
    text_secondary: str
    text_muted: str

    # Brand accent (Studio Teal)
    accent: str
    accent_text: str
    accent_soft: str
    accent_soft_border: str

    # Primary CTA button (high contrast in both modes)
    cta_bg: str
    cta_hover: str
    cta_pressed: str
    cta_fg: str
    cta_disabled_bg: str
    cta_disabled_fg: str

    # Semantic states
    success_bg: str
    success_border: str
    success_text: str

    warning_bg: str
    warning_border: str
    warning_text: str

    danger_bg: str
    danger_border: str
    danger_text: str
    danger_hover_bg: str

    # Interactive control details
    segmented_track_bg: str
    segmented_active_bg: str
    segmented_active_border: str
    toggle_track_off: str
    toggle_thumb: str
    scrollbar_thumb: str
    scrollbar_thumb_hover: str
    selection_bg: str
    selection_fg: str


LIGHT_THEME = ThemePalette(
    name="light",
    is_dark=False,
    bg_canvas="#BFC7D1",
    bg_header="#CCD4DE",
    bg_sidebar="#C7CFD9",
    bg_surface="#D5DCE4",
    bg_surface_alt="#C5CDD7",
    bg_surface_hover="#B8C1CD",
    bg_input="#DEE4EC",
    bg_code="#CFD7E0",
    border="#AEB7C4",
    border_strong="#9BA5B4",
    border_hover="#7B8696",
    text_primary="#131922",
    text_secondary="#2A3342",
    text_muted="#445063",
    accent="#0D746D",
    accent_text="#0A5C56",
    accent_soft="#B8D6D3",
    accent_soft_border="#7CB3AD",
    cta_bg="#0D746D",
    cta_hover="#0B615B",
    cta_pressed="#094F4A",
    cta_fg="#F2F6F9",
    cta_disabled_bg="#B4BECC",
    cta_disabled_fg="#495466",
    success_bg="#BDD9CE",
    success_border="#78B09B",
    success_text="#0B4D37",
    warning_bg="#DFD2B5",
    warning_border="#B88B38",
    warning_text="#663B09",
    danger_bg="#DFC5C8",
    danger_border="#C2858B",
    danger_text="#881B22",
    danger_hover_bg="#D6B4B8",
    segmented_track_bg="#C2CBD5",
    segmented_active_bg="#E0E6EE",
    segmented_active_border="#9FAAB9",
    toggle_track_off="#9AA5B4",
    toggle_thumb="#EEF2F6",
    scrollbar_thumb="#9AA5B4",
    scrollbar_thumb_hover="#7B8696",
    selection_bg="#AED2CE",
    selection_fg="#131922",
)

DARK_THEME = ThemePalette(
    name="dark",
    is_dark=True,
    bg_canvas="#0B0E14",
    bg_header="#111620",
    bg_sidebar="#0E121B",
    bg_surface="#151B26",
    bg_surface_alt="#1C2433",
    bg_surface_hover="#232D3F",
    bg_input="#0F141D",
    bg_code="#0D1119",
    border="#232C3D",
    border_strong="#2E3A50",
    border_hover="#465674",
    text_primary="#F1F5F9",
    text_secondary="#CBD5E1",
    text_muted="#8C9AB0",
    accent="#14B8A6",
    accent_text="#2DD4BF",
    accent_soft="#102C2B",
    accent_soft_border="#1E5B56",
    cta_bg="#14B8A6",
    cta_hover="#2DD4BF",
    cta_pressed="#0D9488",
    cta_fg="#042423",
    cta_disabled_bg="#202838",
    cta_disabled_fg="#7B8BA3",
    success_bg="#0C2A22",
    success_border="#175B49",
    success_text="#6EE7B7",
    warning_bg="#2B200E",
    warning_border="#7C5216",
    warning_text="#FCD34D",
    danger_bg="#34161D",
    danger_border="#7A2836",
    danger_text="#FCA5A5",
    danger_hover_bg="#3D1A21",
    segmented_track_bg="#0F141D",
    segmented_active_bg="#222C3E",
    segmented_active_border="#36445E",
    toggle_track_off="#323E54",
    toggle_thumb="#F8FAFC",
    scrollbar_thumb="#2E3A50",
    scrollbar_thumb_hover="#465674",
    selection_bg="#123836",
    selection_fg="#F1F5F9",
)


def get_theme(name: str) -> ThemePalette:
    """Return ThemePalette for 'dark' or 'light' (defaults to light)."""
    return DARK_THEME if name == "dark" else LIGHT_THEME


def apply_windows_titlebar_theme(widget: QWidget, is_dark: bool) -> None:
    """Apply Windows 10/11 immersive dark mode to the native window titlebar."""
    if os.name != "nt":
        return
    try:
        import ctypes

        hwnd = int(widget.winId())
        if not hwnd:
            return
        value = ctypes.c_int(1 if is_dark else 0)
        dwmapi = ctypes.windll.dwmapi
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (Win11 & Win10 20H1+), fallback 19
        res = dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)
        )
        if res != 0:
            dwmapi.DwmSetWindowAttribute(
                hwnd, 19, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        # Silently ignore in headless/offscreen tests or unsupported OS builds
        pass
