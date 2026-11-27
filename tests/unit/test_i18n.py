"""Unit tests ensuring ES, EN, and IT translation catalogs stay in sync."""

import json
from pathlib import Path

from videocutter.i18n import SUPPORTED_LANGUAGES, Translator


def test_all_locales_have_matching_keys():
    locales_dir = Path("src/videocutter/i18n/locales")
    catalogs = {
        code: json.loads((locales_dir / f"{code}.json").read_text(encoding="utf-8"))
        for code, _ in SUPPORTED_LANGUAGES
    }
    base_keys = set(catalogs["es"].keys())
    assert base_keys
    for code, data in catalogs.items():
        assert set(data.keys()) == base_keys, f"Locale {code} keys mismatch"


def test_translator_switching():
    tr = Translator("es")
    assert tr.t("export.process_btn") == "Procesar video"
    tr.set_language("en")
    assert tr.t("export.process_btn") == "Process video"
    tr.set_language("it")
    assert tr.t("export.process_btn") == "Elabora video"
