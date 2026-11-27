"""Internationalization (ES / EN / IT) support."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SUPPORTED_LANGUAGES: tuple[tuple[str, str], ...] = (
    ("es", "Español"),
    ("en", "English"),
    ("it", "Italiano"),
)

_TRANSLATIONS_DIR = Path(__file__).resolve().parent / "locales"


class Translator:
    """Loads JSON locale tables and resolves formatted translation strings."""

    def __init__(self, language: str = "es") -> None:
        self._catalogs: dict[str, dict[str, str]] = {}
        self._language = "es"
        for code, _ in SUPPORTED_LANGUAGES:
            locale_file = _TRANSLATIONS_DIR / f"{code}.json"
            if locale_file.is_file():
                self._catalogs[code] = json.loads(locale_file.read_text(encoding="utf-8"))
            else:
                self._catalogs[code] = {}
        self.set_language(language)

    @property
    def language(self) -> str:
        return self._language

    def set_language(self, language: str) -> None:
        if language in self._catalogs:
            self._language = language
        else:
            self._language = "es"

    def t(self, key: str, **kwargs: Any) -> str:
        catalog = self._catalogs.get(self._language, {})
        text = catalog.get(key)
        if text is None:
            text = self._catalogs.get("es", {}).get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except Exception:
                return text
        return text


__all__ = ["SUPPORTED_LANGUAGES", "Translator"]
