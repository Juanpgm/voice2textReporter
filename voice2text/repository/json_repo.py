"""
JSON-file repository adapter.

All records are stored in a single newline-delimited JSON file (JSON-ND).
Thread-safety is achieved with a simple threading.Lock.

Suitable for: development, single-worker deployments, small datasets.
Not suitable for: multi-worker processes (use Firebase or a real DB instead).
"""
from __future__ import annotations

import json
import os
import threading
from typing import Optional

from ..config import JSON_DB_PATH
from ..models import VoiceRecord
from .base import BaseRepository


class JsonRepository(BaseRepository):
    """Stores records as JSON lines in a flat file."""

    def __init__(self, path: str = JSON_DB_PATH) -> None:
        self._path = path
        self._lock = threading.Lock()
        # Create the file if it does not exist yet.
        if not os.path.exists(self._path):
            with open(self._path, "w", encoding="utf-8") as fh:
                json.dump([], fh)

    # ── internal helpers ───────────────────────────────────────────────────

    def _load(self) -> list[dict]:
        with open(self._path, "r", encoding="utf-8") as fh:
            try:
                data = json.load(fh)
                return data if isinstance(data, list) else []
            except json.JSONDecodeError:
                return []

    def _save_all(self, records: list[dict]) -> None:
        with open(self._path, "w", encoding="utf-8") as fh:
            json.dump(records, fh, ensure_ascii=False, indent=2)

    # ── public interface ───────────────────────────────────────────────────

    def save(self, record: VoiceRecord) -> VoiceRecord:
        with self._lock:
            records = self._load()
            records.append(record.model_dump())
            self._save_all(records)
        return record

    def get(self, record_id: str) -> Optional[VoiceRecord]:
        with self._lock:
            for row in self._load():
                if row.get("record_id") == record_id:
                    return VoiceRecord(**row)
        return None

    def list_all(self) -> list[VoiceRecord]:
        with self._lock:
            rows = self._load()
        # Sort descending by created_at (ISO string lexicographic order is fine)
        rows.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        return [VoiceRecord(**r) for r in rows]

    def delete(self, record_id: str) -> bool:
        with self._lock:
            records = self._load()
            new_records = [r for r in records if r.get("record_id") != record_id]
            if len(new_records) == len(records):
                return False
            self._save_all(new_records)
        return True
