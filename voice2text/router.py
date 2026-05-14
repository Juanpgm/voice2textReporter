"""
FastAPI router — the public API surface of the voice2text module.

Include this router in any FastAPI application:

    from voice2text import router
    app.include_router(router, prefix="/voice")

Endpoints
---------
POST   /voice/records          Upload audio → transcribe → save
GET    /voice/records           List all records
GET    /voice/records/{id}      Retrieve one record
DELETE /voice/records/{id}      Delete record + audio file
GET    /voice/health            Quick health-check
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from .config import COMPRESS_AUDIO, S3_PREFIX, TIMEZONE
from .dependencies import get_repository, get_storage
from .models import (
    DeleteRecordResponse,
    ListRecordsResponse,
    VoiceRecord,
)
from .transcriber import transcribe

router = APIRouter(tags=["Voice-to-Text"])

# ── Accepted audio MIME types ──────────────────────────────────────────────────
# NOTE: iOS Safari records voice notes as video/mp4 — keep it in the list.
ALLOWED_AUDIO_TYPES: set[str] = {
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/ogg",
    "audio/webm",
    "audio/m4a",
    "audio/x-m4a",
    "audio/mp4",
    "video/mp4",
}


def _now_str() -> str:
    return datetime.now(TIMEZONE).isoformat()


def _build_storage_key(record_id: str, filename: str) -> str:
    """
    Build the object key used in the storage backend.

    Pattern: {S3_PREFIX}/{record_id}/audio_{uuid}{ext}
    The .gz suffix is appended by the storage adapter when compression is on.
    """
    ext = "." + filename.rsplit(".", 1)[-1] if "." in filename else ""
    slug = uuid.uuid4().hex
    return f"{S3_PREFIX}/{record_id}/audio_{slug}{ext}"


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post(
    "/records",
    response_model=VoiceRecord,
    status_code=201,
    summary="Upload a voice note, transcribe it and save the record",
    description="""
Accepts a multipart/form-data request with an audio file.

**Flow**
1. Validate the audio file's MIME type.
2. Transcribe locally with faster-whisper (no API key, no cost).
3. Upload the audio file to the configured storage backend (S3 or local).
4. Persist the record in the configured repository (JSON file or Firestore).
5. Return the complete :class:`VoiceRecord`.

**Optional form fields**
- `title` — human-readable label for the record.
- `language` — override the auto-detected language (BCP-47, e.g. `"en"`, `"es"`).
- `metadata` — JSON string with any extra key-value pairs.
""",
)
async def create_record(
    audio: UploadFile = File(..., description="Audio file (wav, mp3, ogg, webm, m4a, mp4)"),
    title: Optional[str] = Form(None),
    language: Optional[str] = Form(None, description="Language hint, e.g. 'es' or 'en'"),
    metadata: Optional[str] = Form(None, description="JSON string with extra metadata"),
) -> VoiceRecord:
    # ── 1. Validate MIME type ──────────────────────────────────────────────
    if audio.content_type not in ALLOWED_AUDIO_TYPES:
        raise HTTPException(
            status_code=415,
            detail=(
                f"Unsupported media type: '{audio.content_type}'. "
                f"Allowed: {', '.join(sorted(ALLOWED_AUDIO_TYPES))}"
            ),
        )

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    record_id = uuid.uuid4().hex

    # ── 2. Transcribe ──────────────────────────────────────────────────────
    result = transcribe(audio_bytes, filename=audio.filename or "audio", language=language)

    text = result.text if result else ""
    lang = result.language if result else (language or "unknown")
    duration = result.duration_seconds if result else 0.0

    # ── 3. Upload to storage ───────────────────────────────────────────────
    storage = get_storage()
    audio_url: Optional[str] = None
    audio_key: Optional[str] = None

    try:
        key = _build_storage_key(record_id, audio.filename or "audio")
        stored = storage.upload(
            data=audio_bytes,
            key=key,
            content_type=audio.content_type,
            compress=COMPRESS_AUDIO,
        )
        audio_url = stored.url
        audio_key = stored.key
    except Exception as exc:
        # Non-fatal: we keep the transcribed text even if storage fails.
        print(f"[voice2text] Storage upload failed: {exc}")

    # ── 4. Parse optional metadata ─────────────────────────────────────────
    import json as _json

    meta: dict = {}
    if metadata:
        try:
            meta = _json.loads(metadata)
            if not isinstance(meta, dict):
                meta = {}
        except _json.JSONDecodeError:
            pass

    # ── 5. Persist record ──────────────────────────────────────────────────
    repo = get_repository()
    record = VoiceRecord(
        record_id=record_id,
        title=title,
        text=text,
        language=lang,
        duration_seconds=duration,
        audio_url=audio_url,
        audio_key=audio_key,
        audio_filename=audio.filename or "audio",
        created_at=_now_str(),
        metadata=meta,
    )
    return repo.save(record)


@router.get(
    "/records",
    response_model=ListRecordsResponse,
    summary="List all voice records",
)
async def list_records() -> ListRecordsResponse:
    repo = get_repository()
    records = repo.list_all()
    return ListRecordsResponse(success=True, total=len(records), records=records)


@router.get(
    "/records/{record_id}",
    response_model=VoiceRecord,
    summary="Retrieve a single voice record",
)
async def get_record(record_id: str) -> VoiceRecord:
    repo = get_repository()
    record = repo.get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found.")
    return record


@router.delete(
    "/records/{record_id}",
    response_model=DeleteRecordResponse,
    summary="Delete a voice record and its audio file",
)
async def delete_record(record_id: str) -> DeleteRecordResponse:
    repo = get_repository()
    record = repo.get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found.")

    # Delete audio file from storage (best-effort)
    if record.audio_key:
        try:
            get_storage().delete(record.audio_key)
        except Exception as exc:
            print(f"[voice2text] Storage delete failed for '{record.audio_key}': {exc}")

    repo.delete(record_id)
    return DeleteRecordResponse(
        success=True,
        record_id=record_id,
        message="Record and audio file deleted.",
    )


@router.get("/health", summary="Health check", include_in_schema=False)
async def health() -> dict:
    from .config import REPO_BACKEND, STORAGE_BACKEND, WHISPER_MODEL_SIZE

    return {
        "status": "ok",
        "whisper_model": WHISPER_MODEL_SIZE,
        "storage_backend": STORAGE_BACKEND,
        "repo_backend": REPO_BACKEND,
    }
