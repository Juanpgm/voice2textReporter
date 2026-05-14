"""
Integration tests for the FastAPI router.
Uses TestClient + mocked storage and repository.
"""
from __future__ import annotations

import json
import sys
from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    # Patch faster_whisper before any import chain loads it
    fake_segment = MagicMock()
    fake_segment.text = "Texto de prueba"
    fake_info = MagicMock()
    fake_info.language = "es"
    fake_info.duration = 4.2
    fake_model = MagicMock()
    fake_model.transcribe.return_value = ([fake_segment], fake_info)

    with patch.dict(
        sys.modules,
        {"faster_whisper": MagicMock(WhisperModel=MagicMock(return_value=fake_model))},
    ):
        # Reset singletons
        for mod in list(sys.modules.keys()):
            if "voice2text" in mod:
                del sys.modules[mod]

        from voice2text import transcriber
        transcriber._whisper_model = None

        from voice2text.dependencies import get_repository, get_storage
        from voice2text.storage.local_storage import LocalStorage
        from voice2text.repository.json_repo import JsonRepository

        import tempfile, os

        tmp_dir = tempfile.mkdtemp()
        tmp_db = os.path.join(tmp_dir, "test_db.json")

        storage = LocalStorage(base_dir=tmp_dir)
        repo = JsonRepository(path=tmp_db)

        get_storage.cache_clear()
        get_repository.cache_clear()

        from app.main import app
        app.dependency_overrides = {}

        # Override the factories
        app.dependency_overrides[get_storage] = lambda: storage
        app.dependency_overrides[get_repository] = lambda: repo

        yield TestClient(app)


def test_health(client):
    r = client.get("/voice/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_and_list(client):
    audio_bytes = b"\x00" * 64  # dummy bytes
    r = client.post(
        "/voice/records",
        files={"audio": ("test.wav", BytesIO(audio_bytes), "audio/wav")},
        data={"title": "Test note", "language": "es"},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["text"] == "Texto de prueba"
    assert data["title"] == "Test note"
    record_id = data["record_id"]

    r2 = client.get("/voice/records")
    assert r2.status_code == 200
    assert r2.json()["total"] == 1

    r3 = client.get(f"/voice/records/{record_id}")
    assert r3.status_code == 200
    assert r3.json()["record_id"] == record_id

    r4 = client.delete(f"/voice/records/{record_id}")
    assert r4.status_code == 200
    assert r4.json()["success"] is True
