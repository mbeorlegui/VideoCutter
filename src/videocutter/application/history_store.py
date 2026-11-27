"""Local SQLite persistence for match-cutting session history.

Stores only source paths / URLs and session settings — never copies video files.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from videocutter.domain.models import ClipSegment, ExportMode, HistoryEntry, SourceType


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class HistoryStore:
    """Persistent repository of VideoCutter sessions backed by SQLite."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS history_entries (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    source_value TEXT NOT NULL,
                    raw_text TEXT NOT NULL,
                    segments_json TEXT NOT NULL,
                    export_mode TEXT NOT NULL,
                    show_title_overlay INTEGER NOT NULL,
                    download_resolution INTEGER NOT NULL,
                    keep_downloaded_source INTEGER NOT NULL,
                    output_dir TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_history_updated_at ON history_entries(updated_at DESC)"
            )

    def list_entries(self, limit: int = 100) -> list[HistoryEntry]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM history_entries ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_entry(row) for row in rows]

    def get_entry(self, entry_id: str) -> HistoryEntry | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM history_entries WHERE id = ?",
                (entry_id,),
            ).fetchone()
        return self._row_to_entry(row) if row else None

    def save_entry(self, entry: HistoryEntry) -> HistoryEntry:
        now = _utc_now_iso()
        entry_id = entry.id or uuid.uuid4().hex
        created_at = entry.created_at or now
        updated_at = now

        segments_payload = json.dumps(
            [
                {
                    "start_seconds": s.start_seconds,
                    "end_seconds": s.end_seconds,
                    "title": s.title,
                    "raw_line": s.raw_line,
                }
                for s in entry.segments
            ],
            ensure_ascii=False,
        )

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO history_entries (
                    id, name, source_type, source_value, raw_text, segments_json,
                    export_mode, show_title_overlay, download_resolution,
                    keep_downloaded_source, output_dir, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    source_type = excluded.source_type,
                    source_value = excluded.source_value,
                    raw_text = excluded.raw_text,
                    segments_json = excluded.segments_json,
                    export_mode = excluded.export_mode,
                    show_title_overlay = excluded.show_title_overlay,
                    download_resolution = excluded.download_resolution,
                    keep_downloaded_source = excluded.keep_downloaded_source,
                    output_dir = excluded.output_dir,
                    updated_at = excluded.updated_at
                """,
                (
                    entry_id,
                    entry.name,
                    entry.source_type.value,
                    entry.source_value,
                    entry.raw_text,
                    segments_payload,
                    entry.export_mode.value,
                    1 if entry.show_title_overlay else 0,
                    entry.download_resolution,
                    1 if entry.keep_downloaded_source else 0,
                    entry.output_dir,
                    created_at,
                    updated_at,
                ),
            )

        return HistoryEntry(
            id=entry_id,
            name=entry.name,
            source_type=entry.source_type,
            source_value=entry.source_value,
            raw_text=entry.raw_text,
            segments=list(entry.segments),
            export_mode=entry.export_mode,
            show_title_overlay=entry.show_title_overlay,
            download_resolution=entry.download_resolution,
            keep_downloaded_source=entry.keep_downloaded_source,
            output_dir=entry.output_dir,
            created_at=created_at,
            updated_at=updated_at,
        )

    def delete_entry(self, entry_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM history_entries WHERE id = ?", (entry_id,))

    @staticmethod
    def _row_to_entry(row: sqlite3.Row) -> HistoryEntry:
        raw_segments = json.loads(row["segments_json"])
        segments = [
            ClipSegment(
                start_seconds=float(item["start_seconds"]),
                end_seconds=float(item["end_seconds"]),
                title=str(item.get("title", "")),
                raw_line=str(item.get("raw_line", "")),
            )
            for item in raw_segments
        ]
        return HistoryEntry(
            id=str(row["id"]),
            name=str(row["name"]),
            source_type=SourceType(row["source_type"]),
            source_value=str(row["source_value"]),
            raw_text=str(row["raw_text"]),
            segments=segments,
            export_mode=ExportMode(row["export_mode"]),
            show_title_overlay=bool(row["show_title_overlay"]),
            download_resolution=int(row["download_resolution"]),
            keep_downloaded_source=bool(row["keep_downloaded_source"]),
            output_dir=str(row["output_dir"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
