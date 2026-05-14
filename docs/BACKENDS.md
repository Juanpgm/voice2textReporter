# Backends Guide

`voice2text` uses a **ports & adapters** architecture — the storage layer and the
persistence layer are fully swappable via environment variables, without changing any
application code.

---

## Architecture Overview

```
FastAPI Router
      │
      ├── Transcriber (faster-whisper) — always local, no swap needed
      │
      ├── Storage Backend (audio files)
      │       ├── LocalStorage      ← STORAGE_BACKEND=local (default)
      │       └── S3Storage         ← STORAGE_BACKEND=s3
      │
      └── Repository Backend (records / metadata)
              ├── JsonRepository    ← REPO_BACKEND=json (default)
              └── FirebaseRepository ← REPO_BACKEND=firebase
```

The factories in `voice2text/dependencies.py` read the env vars at startup and
return the correct implementation. Both are cached with `@lru_cache(maxsize=1)`.

---

## Storage Backends

### LocalStorage (`STORAGE_BACKEND=local`)

Saves audio files to a local directory. Best for development, single-server deployments,
or when you don't need cloud storage.

**Configuration:**

```bash
STORAGE_BACKEND=local
LOCAL_STORAGE_DIR=voice2text_uploads  # relative or absolute path
COMPRESS_AUDIO=true
```

**How it works:**

1. Creates `LOCAL_STORAGE_DIR` if it doesn't exist.
2. Saves the file to `{LOCAL_STORAGE_DIR}/{key}` (including any subdirectories in the key).
3. Returns a URL of the form `/audio/{key}` — this requires a static file handler at `/audio`.
4. `presigned_url()` simply returns the same static path (no expiration).
5. `delete()` removes the file with `os.unlink()`.

**Static file mount required:**

```python
from fastapi.staticfiles import StaticFiles
app.mount("/audio", StaticFiles(directory="voice2text_uploads"), name="audio")
```

**Pros:**
- Zero cloud dependencies
- No cost
- Instant setup

**Cons:**
- Files lost if the server disk is wiped (containers, ephemeral environments)
- Not suitable for multiple server instances (no shared filesystem)
- No access control on audio files (public static serve)

---

### S3Storage (`STORAGE_BACKEND=s3`)

Stores audio files in an AWS S3 bucket. Suitable for production deployments.

**Configuration:**

```bash
STORAGE_BACKEND=s3
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
S3_BUCKET_NAME=my-bucket
S3_PREFIX=voice-notes
S3_PRESIGNED_URL_EXPIRATION=3600
COMPRESS_AUDIO=true
```

**How it works:**

1. Creates a boto3 S3 client with SigV4 signing (required by most regions).
2. If `COMPRESS_AUDIO=true` (default): gzip-compresses the bytes and appends `.gz` to the key.
3. Calls `s3.put_object()` with `ContentEncoding: gzip` so browsers decompress transparently.
4. `presigned_url()` generates a time-limited signed URL via `generate_presigned_url('get_object')`.
5. On presign failure, falls back to the public S3 URL `https://{bucket}.s3.{region}.amazonaws.com/{key}`.
6. `delete()` calls `s3.delete_object()`.

**Object key pattern:**

```
{S3_PREFIX}/{record_id}/audio_{uuid4hex}{ext}
# Example:
voice-notes/a3f8c1d2.../audio_b4e5f6c7.wav.gz
```

**Bucket policy recommendation:**

Keep the bucket **private** (block all public access). Access to individual files is via
presigned URLs — they expire after `S3_PRESIGNED_URL_EXPIRATION` seconds (default: 1 hour).

**Pros:**
- Durable, scalable, highly available
- Works with multiple server instances
- Presigned URLs provide temporary, secure access
- gzip compression reduces bandwidth and storage cost

**Cons:**
- Requires AWS credentials
- Small cost per request and storage GB
- Presigned URLs expire (clients must refresh them)

---

### Adding a custom storage backend

Implement the `BaseStorage` ABC from `voice2text/storage/base.py`:

```python
from dataclasses import dataclass
from typing import Optional
from abc import ABC, abstractmethod

@dataclass
class StoredFile:
    key: str
    url: str
    size_bytes: int

class BaseStorage(ABC):
    @abstractmethod
    def upload(self, data: bytes, key: str, content_type: str, compress: bool) -> StoredFile: ...
    
    @abstractmethod
    def delete(self, key: str) -> None: ...
    
    @abstractmethod
    def presigned_url(self, key: str, expiration: int) -> Optional[str]: ...
```

Then register it in `voice2text/dependencies.py`:

```python
from functools import lru_cache
from .config import STORAGE_BACKEND

@lru_cache(maxsize=1)
def get_storage():
    if STORAGE_BACKEND == "gcs":
        from .storage.gcs_storage import GCSStorage
        return GCSStorage()
    elif STORAGE_BACKEND == "s3":
        ...
```

---

## Repository Backends

### JsonRepository (`REPO_BACKEND=json`)

Persists records to a local JSON file. Best for development and single-process deployments.

**Configuration:**

```bash
REPO_BACKEND=json
JSON_DB_PATH=voice2text_records.json
```

**How it works:**

1. Reads the JSON file on every read operation (list/get).
2. Writes the entire array back on every write operation (save/delete).
3. Uses `threading.Lock` for thread safety within a single process.
4. `list_all()` sorts records by `created_at` descending (ISO string lexicographic).

**File format:**

```json
[
  {
    "record_id": "a3f8c1d2...",
    "title": "My note",
    "text": "Transcribed text.",
    "language": "es",
    "duration_seconds": 3.8,
    "audio_url": "/audio/...",
    "audio_key": "...",
    "audio_filename": "recording.wav",
    "created_at": "2026-05-14T10:23:45+00:00",
    "metadata": {}
  }
]
```

**Pros:**
- Zero dependencies
- Human-readable, easy to inspect and edit
- No database setup

**Cons:**
- Not safe for multiple concurrent processes (`uvicorn --workers 4`)
- Entire file re-written on every save — gets slow with thousands of records
- No querying / filtering beyond list all + get by ID

---

### FirebaseRepository (`REPO_BACKEND=firebase`)

Persists records to a Firestore collection. Suitable for production and multi-process deployments.

**Configuration:**

```bash
REPO_BACKEND=firebase
FIREBASE_CREDENTIALS_PATH=serviceAccountKey.json
FIRESTORE_COLLECTION=voice_records
```

**How it works:**

1. Lazy-initializes the Firebase Admin SDK on first use.
2. Each `VoiceRecord` becomes a Firestore document with `record_id` as the document ID.
3. `list_all()` queries the collection ordered by `created_at` DESCENDING.
4. `delete()` calls `document.delete()` on the Firestore client.

**Firestore document structure:**

```
voice_records/
  {record_id}/
    record_id: "a3f8c1d2..."
    title: "My note"
    text: "Transcribed text."
    language: "es"
    duration_seconds: 3.8
    audio_url: "https://..."
    audio_key: "voice-notes/..."
    audio_filename: "recording.wav"
    created_at: "2026-05-14T10:23:45+00:00"
    metadata: {}
```

**Getting the service account key:**

1. Go to Firebase Console → your project → ⚙️ Project Settings
2. Service accounts tab → Generate new private key
3. Save the JSON file and set `FIREBASE_CREDENTIALS_PATH` to its path

**Pros:**
- Scales to millions of records
- Safe for multi-process and multi-server deployments
- Real-time listeners possible (Firestore feature)
- Managed infrastructure

**Cons:**
- Requires a Firebase project and credentials
- Small cost at scale (generous free tier)
- Cold-start latency on first request (SDK initialization)

---

### Adding a custom repository backend

Implement the `BaseRepository` ABC from `voice2text/repository/base.py`:

```python
from abc import ABC, abstractmethod
from typing import List, Optional
from ..models import VoiceRecord

class BaseRepository(ABC):
    @abstractmethod
    def save(self, record: VoiceRecord) -> VoiceRecord: ...

    @abstractmethod
    def get(self, record_id: str) -> Optional[VoiceRecord]: ...

    @abstractmethod
    def list_all(self) -> List[VoiceRecord]: ...

    @abstractmethod
    def delete(self, record_id: str) -> None: ...
```

**PostgreSQL example skeleton:**

```python
# voice2text/repository/postgres_repo.py
import psycopg2
from .base import BaseRepository
from ..models import VoiceRecord
from typing import List, Optional

class PostgresRepository(BaseRepository):
    def __init__(self, dsn: str):
        self._dsn = dsn

    def save(self, record: VoiceRecord) -> VoiceRecord:
        with psycopg2.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO voice_records VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (record_id) DO UPDATE SET text=EXCLUDED.text""",
                    (record.record_id, record.title, record.text, record.language,
                     record.duration_seconds, record.audio_url, record.audio_key,
                     record.audio_filename, record.created_at,
                     __import__("json").dumps(record.metadata))
                )
        return record

    def get(self, record_id: str) -> Optional[VoiceRecord]:
        ...  # SELECT WHERE record_id = %s

    def list_all(self) -> List[VoiceRecord]:
        ...  # SELECT * ORDER BY created_at DESC

    def delete(self, record_id: str) -> None:
        ...  # DELETE WHERE record_id = %s
```

Then add it to `dependencies.py`:

```python
elif REPO_BACKEND == "postgres":
    from .repository.postgres_repo import PostgresRepository
    import os
    return PostgresRepository(dsn=os.environ["DATABASE_URL"])
```

---

## Choosing the right combination

| Use case | Storage | Repository |
|----------|---------|------------|
| Local development | `local` | `json` |
| Single-server production | `local` or `s3` | `json` or `firebase` |
| Multi-server / containerized | `s3` | `firebase` |
| Offline / air-gapped | `local` | `json` |
| High-volume production | `s3` | `firebase` or custom PostgreSQL |
