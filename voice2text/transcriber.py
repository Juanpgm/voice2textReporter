"""
Whisper transcription singleton.

Uses faster-whisper (CTranslate2 backend) which runs locally — no API key required.
The model is loaded once and cached in memory for the lifetime of the process.

Key behaviours inherited from api-catatrack:
  - Writes audio bytes to a NamedTemporaryFile because faster-whisper only
    accepts file paths, not in-memory buffers.
  - Deletes the temp file in a try/finally block so disk is not polluted.
  - Returns None on any error so the caller can still save the record
    (audio URL stored, text left as empty string).
"""
from __future__ import annotations

import os
import tempfile
from typing import Optional

from .config import (
    WHISPER_BEAM_SIZE,
    WHISPER_COMPUTE_TYPE,
    WHISPER_DEVICE,
    WHISPER_LANGUAGE,
    WHISPER_MODEL_SIZE,
)
from .models import TranscriptionResult

_whisper_model = None


def _get_whisper_model():
    """Load the faster-whisper model once (singleton pattern)."""
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel  # lazy import

        print(f"[voice2text] Loading faster-whisper model '{WHISPER_MODEL_SIZE}'…")
        _whisper_model = WhisperModel(
            WHISPER_MODEL_SIZE,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
        )
        print(f"[voice2text] Model '{WHISPER_MODEL_SIZE}' ready.")
    return _whisper_model


def transcribe(
    audio_bytes: bytes,
    filename: str,
    language: Optional[str] = None,
) -> Optional[TranscriptionResult]:
    """
    Transcribe *audio_bytes* and return a :class:`TranscriptionResult`.

    Parameters
    ----------
    audio_bytes:
        Raw audio file content (any format supported by ffmpeg/faster-whisper).
    filename:
        Original filename — used only to infer the file extension for the
        temporary file (so faster-whisper picks the right decoder).
    language:
        BCP-47 language hint (e.g. ``"es"``, ``"en"``).  Falls back to
        ``WHISPER_LANGUAGE`` env var (default ``"es"``).

    Returns
    -------
    TranscriptionResult or None
        ``None`` if transcription fails for any reason.
    """
    lang = language or WHISPER_LANGUAGE
    ext = os.path.splitext(filename)[1] or ".wav"

    try:
        model = _get_whisper_model()

        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            segments, info = model.transcribe(
                tmp_path,
                language=lang,
                beam_size=WHISPER_BEAM_SIZE,
            )
            text = " ".join(seg.text.strip() for seg in segments)
        finally:
            os.unlink(tmp_path)

        print(
            f"[voice2text] Transcribed '{filename}': "
            f"{len(text)} chars, {info.duration:.1f}s, lang={info.language}"
        )
        return TranscriptionResult(
            filename=filename,
            text=text,
            language=info.language,
            duration_seconds=round(info.duration, 2),
        )

    except Exception as exc:
        print(f"[voice2text] Transcription error for '{filename}': {exc}")
        return None
