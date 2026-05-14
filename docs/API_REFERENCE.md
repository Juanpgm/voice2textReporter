# API Reference

Complete reference for all endpoints exposed by the `voice2text` router.

All endpoints are mounted under the prefix configured in `include_router()`.  
Default prefix in the example app: **`/voice`**

---

## Base URL

```
http://localhost:8000/voice
```

---

## Endpoints summary

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/records` | Upload audio, transcribe, save | Optional |
| `GET` | `/records` | List all records | Optional |
| `GET` | `/records/{record_id}` | Get a single record | Optional |
| `DELETE` | `/records/{record_id}` | Delete record + audio file | Optional |
| `GET` | `/health` | Health check (hidden from docs) | None |

---

## POST `/records`

Upload a voice note audio file. The server transcribes it locally, stores the audio,
persists the record with a timestamp and returns the complete record.

### Request

**Content-Type:** `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|:--------:|-------------|
| `audio` | `file` | ✅ | Audio file. See [Supported formats](#supported-audio-formats). |
| `title` | `string` | ❌ | Human-readable label for this record. |
| `language` | `string` | ❌ | BCP-47 language code to force (`"es"`, `"en"`, `"fr"`, …). Auto-detected when omitted. |
| `metadata` | `string` (JSON) | ❌ | JSON object string with any extra key-value pairs attached to the record. |

### Supported audio formats

| MIME type | Extension | Notes |
|-----------|-----------|-------|
| `audio/wav` | `.wav` | |
| `audio/mpeg` | `.mp3` | |
| `audio/mp3` | `.mp3` | |
| `audio/ogg` | `.ogg` | |
| `audio/webm` | `.webm` | Browser `MediaRecorder` default (Chrome/Firefox) |
| `audio/m4a` | `.m4a` | |
| `audio/x-m4a` | `.m4a` | |
| `audio/mp4` | `.mp4` | |
| `video/mp4` | `.mp4` | **iOS Safari** sends voice recordings as `video/mp4` |

### Response `201 Created`

```json
{
  "record_id": "a3f8c1d2e4b57890abcdef1234567890",
  "title": "Field inspection — sector 3",
  "text": "El árbol en la esquina está bloqueando la vía peatonal.",
  "language": "es",
  "duration_seconds": 5.4,
  "audio_url": "/audio/recordings/a3f8c1d2/audio_uuid.wav",
  "audio_key": "recordings/a3f8c1d2/audio_uuid.wav",
  "audio_filename": "recording.wav",
  "created_at": "2026-05-14T10:23:45-05:00",
  "metadata": {
    "inspector_id": "INS-001",
    "zone": "north"
  }
}
```

### Error responses

| Code | Cause |
|------|-------|
| `400` | Empty file uploaded |
| `415` | Unsupported MIME type |
| `500` | Internal server error (storage or repository failure) |

### curl example

```bash
curl -X POST http://localhost:8000/voice/records \
  -F "audio=@recording.wav" \
  -F "title=My note" \
  -F "language=es" \
  -F 'metadata={"inspector":"Juan"}'
```

### Python `httpx` example

```python
import httpx

with open("recording.wav", "rb") as f:
    r = httpx.post(
        "http://localhost:8000/voice/records",
        files={"audio": ("recording.wav", f, "audio/wav")},
        data={"title": "My note", "language": "es"},
    )
print(r.json())
```

### JavaScript `fetch` example

```javascript
const formData = new FormData();
formData.append("audio", audioBlob, "recording.webm");
formData.append("title", "My note");
formData.append("language", "es");

const res = await fetch("/voice/records", {
  method: "POST",
  body: formData,
});
const record = await res.json();
console.log(record.text);
```

---

## GET `/records`

Returns all voice records sorted by `created_at` descending (newest first).

### Response `200 OK`

```json
{
  "success": true,
  "total": 2,
  "records": [
    {
      "record_id": "b1c2d3e4...",
      "title": "Second note",
      "text": "Segunda nota de voz.",
      "language": "es",
      "duration_seconds": 2.1,
      "audio_url": "/audio/recordings/b1c2d3/audio_xyz.wav",
      "audio_key": "recordings/b1c2d3/audio_xyz.wav",
      "audio_filename": "note2.wav",
      "created_at": "2026-05-14T11:00:00+00:00",
      "metadata": {}
    },
    {
      "record_id": "a3f8c1d2...",
      "title": "First note",
      "text": "Primera nota de voz.",
      "language": "es",
      "duration_seconds": 3.8,
      "audio_url": "/audio/recordings/a3f8c1/audio_abc.wav",
      "audio_key": "recordings/a3f8c1/audio_abc.wav",
      "audio_filename": "note1.wav",
      "created_at": "2026-05-14T10:23:45+00:00",
      "metadata": {}
    }
  ]
}
```

### curl example

```bash
curl http://localhost:8000/voice/records
```

---

## GET `/records/{record_id}`

Retrieves a single voice record by its ID.

### Path parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `record_id` | `string` | The unique ID of the record (returned by POST) |

### Response `200 OK`

```json
{
  "record_id": "a3f8c1d2e4b57890abcdef1234567890",
  "title": "My note",
  "text": "Transcribed text here.",
  "language": "es",
  "duration_seconds": 5.4,
  "audio_url": "/audio/recordings/...",
  "audio_key": "recordings/...",
  "audio_filename": "recording.wav",
  "created_at": "2026-05-14T10:23:45+00:00",
  "metadata": {}
}
```

### Error responses

| Code | Cause |
|------|-------|
| `404` | Record not found |

### curl example

```bash
curl http://localhost:8000/voice/records/a3f8c1d2e4b57890
```

---

## DELETE `/records/{record_id}`

Deletes the record from the repository **and** its audio file from the storage backend.

Storage deletion is best-effort: if the audio file cannot be deleted (e.g. already
removed manually from S3), the record is still deleted from the repository and the
endpoint returns success.

### Path parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `record_id` | `string` | The unique ID of the record to delete |

### Response `200 OK`

```json
{
  "success": true,
  "record_id": "a3f8c1d2e4b57890",
  "message": "Record and audio file deleted."
}
```

### Error responses

| Code | Cause |
|------|-------|
| `404` | Record not found |

### curl example

```bash
curl -X DELETE http://localhost:8000/voice/records/a3f8c1d2e4b57890
```

---

## GET `/health`

Lightweight health check. **Hidden from the OpenAPI/Swagger docs.**
Suitable for container health checks (Kubernetes liveness probe, Railway health check, etc.).

### Response `200 OK`

```json
{
  "status": "ok",
  "whisper_model": "base",
  "storage_backend": "local",
  "repo_backend": "json"
}
```

### curl example

```bash
curl http://localhost:8000/voice/health
```

---

## Data Models

### `VoiceRecord`

| Field | Type | Description |
|-------|------|-------------|
| `record_id` | `string` | Unique hex ID (UUID v4 without dashes) |
| `title` | `string \| null` | Optional human label |
| `text` | `string` | Full transcription text. Empty string if transcription failed. |
| `language` | `string` | Detected or forced language code (BCP-47) |
| `duration_seconds` | `number` | Audio duration in seconds |
| `audio_url` | `string \| null` | URL to access/download the audio file. `null` if upload failed. |
| `audio_key` | `string \| null` | Storage key (S3 object key or local relative path) |
| `audio_filename` | `string` | Original filename from the upload |
| `created_at` | `string` | ISO-8601 timestamp with timezone |
| `metadata` | `object` | Any extra key-value pairs from the `metadata` form field |

### `ListRecordsResponse`

| Field | Type | Description |
|-------|------|-------------|
| `success` | `boolean` | Always `true` on 200 |
| `total` | `integer` | Total number of records |
| `records` | `VoiceRecord[]` | Array sorted by `created_at` descending |

### `DeleteRecordResponse`

| Field | Type | Description |
|-------|------|-------------|
| `success` | `boolean` | `true` if the record was deleted |
| `record_id` | `string` | ID of the deleted record |
| `message` | `string` | Human-readable confirmation |
