"""
Firebase / Firestore repository adapter.

Uses the firebase-admin SDK.  Requires FIREBASE_CREDENTIALS_PATH (path to the
service-account JSON file) and FIRESTORE_COLLECTION env vars.
"""
from __future__ import annotations

from typing import Optional

from ..config import FIREBASE_CREDENTIALS_PATH, FIRESTORE_COLLECTION
from ..models import VoiceRecord
from .base import BaseRepository

_db = None


def _get_db():
    global _db
    if _db is None:
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            cred = credentials.Certificate(FIREBASE_CREDENTIALS_PATH)
            firebase_admin.initialize_app(cred)
        _db = firestore.client()
    return _db


class FirebaseRepository(BaseRepository):
    """Stores records as documents in a Firestore collection."""

    def __init__(self, collection: str = FIRESTORE_COLLECTION) -> None:
        self._col = collection

    # ── public interface ───────────────────────────────────────────────────

    def save(self, record: VoiceRecord) -> VoiceRecord:
        db = _get_db()
        db.collection(self._col).document(record.record_id).set(record.model_dump())
        return record

    def get(self, record_id: str) -> Optional[VoiceRecord]:
        db = _get_db()
        doc = db.collection(self._col).document(record_id).get()
        if doc.exists:
            return VoiceRecord(**doc.to_dict())
        return None

    def list_all(self) -> list[VoiceRecord]:
        db = _get_db()
        docs = (
            db.collection(self._col)
            .order_by("created_at", direction="DESCENDING")
            .stream()
        )
        return [VoiceRecord(**doc.to_dict()) for doc in docs]

    def delete(self, record_id: str) -> bool:
        db = _get_db()
        ref = db.collection(self._col).document(record_id)
        if not ref.get().exists:
            return False
        ref.delete()
        return True
