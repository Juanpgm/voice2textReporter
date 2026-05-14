# Integration Guide

How to embed `voice2text` into any existing FastAPI project.

---

## Overview

`voice2text` is a self-contained FastAPI `APIRouter`. It manages its own:

- Configuration (env vars via `config.py`)
- Storage backend (local or S3)
- Repository backend (JSON or Firestore)
- Whisper model singleton

You only need to **mount the router** and optionally configure env vars.

---

## Method 1 — Copy the package (recommended)

Copy the `voice2text/` directory into your project:

```
your-project/
├── voice2text/          ← paste here
│   ├── __init__.py
│   ├── config.py
│   ├── models.py
│   ├── transcriber.py
│   ├── dependencies.py
│   ├── router.py
│   ├── storage/
│   └── repository/
├── your_app/
│   └── main.py
└── requirements.txt
```

Then mount the router:

```python
# your_app/main.py
from fastapi import FastAPI
from voice2text import router as voice_router   # ← import

app = FastAPI()

app.include_router(voice_router, prefix="/voice")  # ← mount
```

The module is now available at `/voice/records`, `/voice/health`, etc.

---

## Method 2 — Install as a local package (editable)

If you keep `voice2textReporter` as a sibling directory:

```
workspace/
├── voice2textReporter/   ← this repo
└── your-project/
    └── your_app/main.py
```

Add a `pyproject.toml` (or `setup.py`) to `voice2textReporter/` and install it:

```toml
# voice2textReporter/pyproject.toml
[project]
name = "voice2text"
version = "1.0.0"
dependencies = [
    "fastapi>=0.115",
    "faster-whisper>=1.0.0",
    "boto3>=1.34",
    "pydantic>=2",
    "python-dotenv",
    "aiofiles",
]
```

```bash
# from your-project/
pip install -e ../voice2textReporter
```

Then import normally:

```python
from voice2text import router as voice_router
```

---

## Mounting options

### Default prefix `/voice`

```python
app.include_router(voice_router, prefix="/voice")
# → POST /voice/records
# → GET  /voice/records
# → GET  /voice/records/{id}
# → DELETE /voice/records/{id}
# → GET  /voice/health
```

### Custom prefix

```python
app.include_router(voice_router, prefix="/api/v1/transcription")
# → POST /api/v1/transcription/records
```

### With authentication dependency

```python
from fastapi import Depends
from your_app.auth import require_auth

app.include_router(
    voice_router,
    prefix="/voice",
    dependencies=[Depends(require_auth)],
)
```

All 5 endpoints will require authentication automatically.

### With a custom tag in OpenAPI docs

```python
app.include_router(
    voice_router,
    prefix="/voice",
    tags=["Voice Notes"],   # overrides the default "Voice-to-Text" tag
)
```

---

## Serving local audio files

When using `STORAGE_BACKEND=local`, audio is saved to `LOCAL_STORAGE_DIR` and the
returned `audio_url` is a relative path like `/audio/recordings/.../audio_xxx.wav`.

You need to mount a static files handler so those URLs resolve:

```python
import os
from fastapi.staticfiles import StaticFiles
from voice2text.config import LOCAL_STORAGE_DIR, STORAGE_BACKEND

if STORAGE_BACKEND == "local":
    os.makedirs(LOCAL_STORAGE_DIR, exist_ok=True)
    app.mount("/audio", StaticFiles(directory=LOCAL_STORAGE_DIR), name="audio")
```

> **Note:** Mount the static files handler **before** calling `include_router()`,
> or use `app.mount()` after all routes are registered — FastAPI resolves static
> mounts last by default.

---

## CORS

Add CORS middleware using the list of origins from the module's config:

```python
from fastapi.middleware.cors import CORSMiddleware
from voice2text.config import CORS_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

`CORS_ORIGINS` is set via the `CORS_ORIGINS` env var (comma-separated, default `*`).

---

## Accessing Pydantic models

Import the data models for type hints or response validation in your own endpoints:

```python
from voice2text.models import VoiceRecord, ListRecordsResponse
```

---

## Accessing the repository directly

If you need to query voice records from your own endpoints (e.g. to join with your
own data), you can call the repository factory:

```python
from voice2text.dependencies import get_repository

@app.get("/my-endpoint")
async def my_endpoint():
    repo = get_repository()
    records = repo.list_all()          # List[VoiceRecord]
    record  = repo.get("record_id")    # Optional[VoiceRecord]
    return records
```

---

## Minimal integration example

```python
# main.py — complete minimal example
from fastapi import FastAPI
from voice2text import router as voice_router

app = FastAPI(title="My App")
app.include_router(voice_router, prefix="/voice")
```

```bash
# .env
STORAGE_BACKEND=local
REPO_BACKEND=json
WHISPER_MODEL_SIZE=base
WHISPER_LANGUAGE=es
```

```bash
uvicorn main:app --reload
# → POST http://localhost:8000/voice/records
```

That's it. No database setup, no cloud credentials for local development.

---

## Django integration (non-FastAPI projects)

The `voice2text` module is FastAPI-specific, but the core logic (Whisper transcription
and storage) can be extracted and reused in any Python framework:

```python
# In a Django view
from voice2text.transcriber import transcribe
from voice2text.dependencies import get_storage, get_repository
from voice2text.models import VoiceRecord
import uuid
from datetime import datetime, timezone

def upload_voice_note(request):
    audio_bytes = request.FILES["audio"].read()
    filename    = request.FILES["audio"].name

    result = transcribe(audio_bytes, filename, language="es")

    storage = get_storage()
    stored  = storage.upload(audio_bytes, key=f"notes/{uuid.uuid4().hex}.wav",
                             content_type="audio/wav", compress=True)

    record = VoiceRecord(
        record_id=uuid.uuid4().hex,
        text=result.text if result else "",
        language=result.language if result else "unknown",
        duration_seconds=result.duration_seconds if result else 0.0,
        audio_url=stored.url,
        audio_key=stored.key,
        audio_filename=filename,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    get_repository().save(record)
    return JsonResponse(record.model_dump())
```
