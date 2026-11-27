"""Unit tests for SQLite HistoryStore (paths/URLs only, never copying video bytes)."""

from pathlib import Path

from videocutter.application.history_store import HistoryStore
from videocutter.domain.models import ClipSegment, ExportMode, HistoryEntry, SourceType


def test_history_store_crud(tmp_path: Path):
    store = HistoryStore(tmp_path / "history.db")
    assert store.list_entries() == []

    entry = HistoryEntry(
        id="",
        name="Fecha 5 vs River",
        source_type=SourceType.LOCAL,
        source_value=r"C:\Videos\fecha5.mp4",
        raw_text="12:30 - 12:45 Salida",
        segments=[ClipSegment(750.0, 765.0, "Salida", "12:30 - 12:45 Salida")],
        export_mode=ExportMode.CONCAT,
        show_title_overlay=True,
        download_resolution=720,
        keep_downloaded_source=False,
        output_dir=r"C:\Videos\Out",
        created_at="",
        updated_at="",
    )

    saved = store.save_entry(entry)
    assert saved.id
    assert saved.created_at
    assert saved.updated_at

    loaded = store.get_entry(saved.id)
    assert loaded is not None
    assert loaded.name == "Fecha 5 vs River"
    assert loaded.source_value == r"C:\Videos\fecha5.mp4"
    assert loaded.show_title_overlay is True
    assert len(loaded.segments) == 1
    assert loaded.segments[0].title == "Salida"

    # Update existing entry
    loaded.name = "Fecha 5 - Editado"
    loaded.export_mode = ExportMode.SEPARATE
    store.save_entry(loaded)

    entries = store.list_entries()
    assert len(entries) == 1
    assert entries[0].name == "Fecha 5 - Editado"
    assert entries[0].export_mode == ExportMode.SEPARATE

    # Delete entry
    store.delete_entry(saved.id)
    assert store.list_entries() == []
