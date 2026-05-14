"""
Pydantic models for the voice2text module.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TranscriptionResult(BaseModel):
    """Raw output from the Whisper transcriber."""

    filename: str
    text: str
    language: str
    duration_seconds: float


class VoiceRecord(BaseModel):
    """
    A single voice-note record as persisted and returned by the API.

    Fields
    ------
    record_id       Unique identifier generated at creation time (UUID4).
    title           Optional human-readable label supplied by the caller.
    text            Transcribed text from the audio.
    language        ISO 639-1 language code detected by Whisper (e.g. "es", "en").
    duration_seconds Duration of the original audio clip.
    audio_url       Public or presigned URL to the stored audio file.
                    ``None`` when storage upload failed (non-fatal: text is kept).
    audio_key       Storage key / relative path of the audio file.
    audio_filename  Original filename uploaded by the client.
    created_at      ISO-8601 timestamp in the configured timezone.
    metadata        Free-form dict for extra context supplied by the caller.
    """

    record_id: str
    title: Optional[str] = None
    text: str
    language: str
    duration_seconds: float
    audio_url: Optional[str] = None
    audio_key: Optional[str] = None
    audio_filename: str
    created_at: str
    metadata: dict = Field(default_factory=dict)


class CreateRecordRequest(BaseModel):
    """Optional JSON body fields that complement the multipart upload."""

    title: Optional[str] = None
    language: Optional[str] = None   # override auto-detect
    metadata: dict = Field(default_factory=dict)


class ListRecordsResponse(BaseModel):
    success: bool
    total: int
    records: list[VoiceRecord]


class DeleteRecordResponse(BaseModel):
    success: bool
    record_id: str
    message: str
