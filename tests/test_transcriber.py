"""
Tests for the transcriber module.

These tests mock faster-whisper so they run without GPU or model download.
"""
from __future__ import annotations

import importlib
import sys
from unittest.mock import MagicMock, patch


def _make_fake_segment(text: str):
    seg = MagicMock()
    seg.text = text
    return seg


def _make_fake_info(language: str = "es", duration: float = 3.5):
    info = MagicMock()
    info.language = language
    info.duration = duration
    return info


def test_transcribe_returns_result():
    # Patch WhisperModel before importing transcriber
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        [_make_fake_segment("Hola mundo")],
        _make_fake_info("es", 2.1),
    )

    with patch.dict(
        sys.modules,
        {"faster_whisper": MagicMock(WhisperModel=MagicMock(return_value=fake_model))},
    ):
        # Force re-import so the singleton picks up the mock
        if "voice2text.transcriber" in sys.modules:
            del sys.modules["voice2text.transcriber"]
        from voice2text import transcriber as t

        t._whisper_model = None  # reset singleton
        result = t.transcribe(b"fake-audio", "test.wav", language="es")

    assert result is not None
    assert result.text == "Hola mundo"
    assert result.language == "es"
    assert result.duration_seconds == 2.1


def test_transcribe_returns_none_on_error():
    with patch.dict(
        sys.modules,
        {"faster_whisper": MagicMock(WhisperModel=MagicMock(side_effect=RuntimeError("fail")))},
    ):
        if "voice2text.transcriber" in sys.modules:
            del sys.modules["voice2text.transcriber"]
        from voice2text import transcriber as t

        t._whisper_model = None
        result = t.transcribe(b"fake-audio", "test.wav")

    assert result is None
