"""
Abstract repository adapter.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from ..models import VoiceRecord


class BaseRepository(ABC):

    @abstractmethod
    def save(self, record: VoiceRecord) -> VoiceRecord:
        """Persist a record and return it (with any generated fields)."""

    @abstractmethod
    def get(self, record_id: str) -> Optional[VoiceRecord]:
        """Return the record by ID or None if not found."""

    @abstractmethod
    def list_all(self) -> list[VoiceRecord]:
        """Return all records ordered by created_at descending."""

    @abstractmethod
    def delete(self, record_id: str) -> bool:
        """Delete a record. Returns True if deleted, False if not found."""
