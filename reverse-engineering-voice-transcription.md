# Reverse Engineering: Voice Recording → Transcription → Storage

**Source project:** api-catatrack (API Artefacto 360 DAGMA — environmental inspection field tool)  
**Stack:** FastAPI + faster-whisper + AWS S3 + Firebase/Firestore  
**Document purpose:** Replication guide for `voice2textReporter` — a generic, plug-and-play module  
**Date:** 2026-05-14

---

## 1. Feature Overview

Field inspectors using a mobile PWA can record a voice note while filling out a
"requerimiento" (complaint/requirement) form. The API receives the audio file,
transcribes it locally using OpenAI Whisper (via the `faster-whisper` CTranslate2
backend), compresses the audio with gzip, uploads it to S3, and persists both the
transcript text and the S3 URL in Firestore alongside the full record.
The transcription happens **before** compression so the raw bytes (not the compressed
ones) are fed to Whisper.

---

## 2. Architecture & File Map

| File | Role in the original feature |
|------|------------------------------|
| `app/routes/artefacto_360_routes.py` | Contains the Whisper singleton, transcription helper, S3 client factory, and the `POST /registrar-requerimiento` endpoint |
| `requirements.txt` | Lists `faster-whisper>=1.0.0` and `boto3==1.34.0` |
| `.env.example` | Documents `WHISPER_MODEL_SIZE`, `AWS_*`, `S3_BUCKET_NAME` |

---

## 3. Dependencies & Configuration

### Required packages

**Backend:**
- `faster-whisper>=1.0.0` — CTranslate2-optimized Whisper inference. Runs locally, no API key.
- `boto3==1.34.0` — AWS SDK for Python; used to upload compressed audio to S3.
- `fastapi==0.104.1` — HTTP framework.
- `python-multipart==0.0.6` — enables `UploadFile` (multipart form parsing).

### Environment variables

| Variable | Purpose | Default in original |
|----------|---------|---------------------|
| `WHISPER_MODEL_SIZE` | Whisper model to load (`tiny`, `base`, `small`, `medium`, `large-v2`) | `base` |
| `AWS_ACCESS_KEY_ID` | AWS credentials | — |
| `AWS_SECRET_ACCESS_KEY` | AWS credentials | — |
| `AWS_REGION` | S3 bucket region | `us-east-2` |
| `S3_BUCKET_NAME` | Target bucket | `catatrack-photos` |

---

## 4. Data Models

### Firestore document — `requerimientos/{vid}_{rid}`

```python
{
    "vid": str,                   # Visit ID, e.g. "VID-1"
    "rid": str,                   # Requirement ID, e.g. "REQ-1"
    "rid_number": int,
    "datos_solicitante": dict,    # Free-form requester info
    "tipo_requerimiento": str,
    "requerimiento": str,         # Requirement description
    "observaciones": str,
    "direccion": Optional[str],
    "barrio_vereda": Optional[str],
    "comuna_corregimiento": Optional[str],
    "coords": {"type": "Point", "coordinates": [lng, lat]},
    "estado": str,                # Default "Pendiente"
    "nota_voz_url": Optional[str],  # S3 URL of compressed audio
    "transcripciones": Optional[list[dict]],  # List of TranscriptionResult dicts
    "documentos_urls": list[dict],
    "fecha_registro": str,        # ISO-8601, Colombia TZ (UTC-5)
    "organismos_encargados": list[str],
    "created_at": str,
    "timestamp": str,
}
```

### TranscriptionResult (dict, embedded in the record)

```python
{
    "archivo": str,               # original filename
    "transcripcion": str,         # full transcript text
    "idioma": str,                # ISO 639-1, e.g. "es"
    "duracion_segundos": float,
}
```

---

## 5. API Contract

### POST `/registrar-requerimiento`

**Content-Type:** `multipart/form-data`  
**Auth required:** No (public endpoint in the original)

**Form fields:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `vid` | string | ✅ | Visit ID |
| `datos_solicitante` | JSON string | ✅ | Requester info dict |
| `tipo_requerimiento` | string | ✅ | Category |
| `requerimiento` | string | ✅ | Description |
| `observaciones` | string | ✅ | Additional observations |
| `coords` | JSON string | ✅ | GeoJSON Point `{"type":"Point","coordinates":[lng,lat]}` |
| `organismos_encargados` | JSON array string | ✅ | List of managing organisms |
| `direccion` | string | ❌ | Human-readable address |
| `nota_voz` | `UploadFile` | ❌ | Audio file |
| `fotos` | `List[UploadFile]` | ❌ | Photos / documents |

**Success response (200):**
```json
{
  "success": true,
  "vid": "VID-1",
  "rid": "REQ-1",
  "nota_voz_url": "https://bucket.s3.amazonaws.com/requerimientos/VID-1/REQ-1/nota_voz_<uuid>.mp3.gz",
  "transcripciones": [
    {
      "archivo": "recording.mp3",
      "transcripcion": "El árbol está bloqueando la vía…",
      "idioma": "es",
      "duracion_segundos": 8.4
    }
  ],
  ...
}
```

**Error cases:**
- `415` — audio content_type not in the allowed set
- `500` — S3 upload error (transcript is still saved; `nota_voz_url` will be `null`)

---

## 6. Core Business Logic

### Whisper singleton

```python
_whisper_model = None

def _get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        model_size = os.getenv("WHISPER_MODEL_SIZE", "base")
        _whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _whisper_model
```

**Critical invariant:** the model is loaded lazily on the first request, not at import time.
This keeps startup fast and avoids loading a large model if the endpoint is never called.

### Transcription helper

```python
def _transcribir_audio_whisper(audio_bytes: bytes, filename: str, language: str = "es") -> Optional[dict]:
    import tempfile
    model = _get_whisper_model()
    ext = os.path.splitext(filename)[1] or ".wav"

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    try:
        segments, info = model.transcribe(tmp_path, language=language, beam_size=5)
        texto = " ".join(seg.text.strip() for seg in segments)
    finally:
        os.unlink(tmp_path)   # always clean up

    return {
        "archivo": filename,
        "transcripcion": texto,
        "idioma": info.language,
        "duracion_segundos": round(info.duration, 2),
    }
```

**Why temp file?** `faster-whisper` only accepts a file path, not a bytes buffer.
The temp file is unlinked immediately after transcription so disk space is not wasted.

### S3 upload with gzip compression

```python
audio_filename = f"requerimientos/{vid}/{rid}/nota_voz_{uuid.uuid4().hex}{audio_extension}.gz"
compressed_content = gzip.compress(audio_content)

s3_client.put_object(
    Bucket=bucket_name,
    Key=audio_filename,
    Body=compressed_content,
    ContentType=nota_voz.content_type,
    ContentEncoding="gzip",       # tells the browser to decompress transparently
)
```

**Order matters:** transcription happens on the raw bytes **before** compression.
Compressing first and then trying to transcribe `.gz` would fail.

### Allowed audio MIME types

```python
allowed_audio_types = [
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/ogg",
    "audio/webm", "audio/m4a", "audio/x-m4a", "audio/mp4",
    "video/mp4",   # iOS Safari records voice notes as video/mp4
]
```

### S3 client factory

```python
def get_s3_client():
    return boto3.client(
        "s3",
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        region_name=os.getenv("AWS_REGION", "us-east-2"),
        config=BotoConfig(signature_version="s3v4"),   # required by many regions
    )
```

---

## 7. Frontend Implementation (reference only)

From `ejemplo_frontend_svelte.js` (not fully explored, but inferred from form fields):

```javascript
const formData = new FormData();
formData.append("vid", "VID-1");
formData.append("nota_voz", audioBlob, "recording.webm");
// ...other fields

const res = await fetch("/registrar-requerimiento", {
    method: "POST",
    body: formData,
});
const data = await res.json();
console.log(data.transcripciones[0].transcripcion);
```

Recording is done via the browser's `MediaRecorder` API. On iOS Safari the
resulting blob has MIME type `video/mp4` even for audio-only recordings — the
backend's allowed types list includes this explicitly.

---

## 8. Integrations & External Services

| Service | Purpose | SDK | Failure behavior |
|---------|---------|-----|-----------------|
| faster-whisper (local) | Audio transcription | `faster_whisper.WhisperModel` | Returns `None`; record saved without transcript |
| AWS S3 | Audio file storage | `boto3` | `nota_voz_url` set to `None`; transcript still saved |
| Firebase Firestore | Record persistence | `firebase-admin` | Raises `HTTPException(500)` |

---

## 9. Security & Access Control

- **Auth:** The `registrar-requerimiento` endpoint is public in the original (no `Depends(get_current_user)`).
- **Input validation:** MIME type check on `nota_voz.content_type` before reading bytes.
- **File size limit:** Not explicitly set in the code — relies on reverse-proxy limits (nginx/Railway).
- **Path traversal:** Audio key is built with `uuid.uuid4().hex` — no user-controlled path segments.
- **Credentials:** AWS credentials loaded from env vars, never hardcoded.

---

## 10. Replication Guide

### Prerequisites
- [ ] Python 3.11+
- [ ] `ffmpeg` installed (required by faster-whisper for audio decoding)
- [ ] AWS S3 bucket (or use local storage for dev)
- [ ] Optional: Firebase project + service account JSON

### Implementation order

1. **Install dependencies**
   ```bash
   pip install faster-whisper boto3 fastapi python-multipart python-dotenv
   ```

2. **Configure environment** — copy `.env.example` → `.env`, fill AWS / Firebase vars.

3. **Whisper singleton** — implement `_get_whisper_model()` with `WhisperModel(model_size, device="cpu", compute_type="int8")`.

4. **Transcription helper** — write audio bytes to a `NamedTemporaryFile`, call `model.transcribe(path, language=lang, beam_size=5)`, join segment texts, delete temp file.

5. **S3 upload** — create boto3 client with `signature_version="s3v4"`, `gzip.compress()` the audio, `put_object()` with `ContentEncoding="gzip"`.

6. **FastAPI endpoint** — `POST` accepting `UploadFile` + `Form` fields, validate MIME, transcribe, upload, save to DB, return JSON.

7. **Persist record** — save transcript + S3 URL + timestamp to your DB of choice.

8. **Test end-to-end** — send a `.wav` file via `curl` or Swagger UI, verify the response contains `transcripcion`.

### Known gotchas

- **`video/mp4` for iOS voice notes.** iOS Safari sends `video/mp4` as the content_type even for audio-only recordings recorded via `MediaRecorder`. If you forget this entry in the allowed types list, every iOS user gets a 415 error.

- **Temp file extension matters.** `faster-whisper` passes the file to ffmpeg which infers the decoder from the extension. If you always write `.wav` for an `.ogg` file, ffmpeg may fail or produce garbage output. Always use `os.path.splitext(filename)[1] or ".wav"`.

- **Transcribe before compress.** gzip changes the file content; Whisper cannot decode a gzip-compressed audio file. Always transcribe from the raw bytes.

- **`ContentEncoding: gzip` vs. serving the file.** When a browser downloads the file directly from S3, the `ContentEncoding: gzip` header tells it to decompress transparently. This is correct for playback but means the `Content-Length` header reflects the compressed size, not the audio duration.

- **`compute_type="int8"` for CPU.** The original uses `int8` quantization. This is necessary for reasonable CPU performance. On GPU, use `float16` instead.

- **`beam_size=5` is the Whisper default.** Lower values (e.g. `1`) are faster but less accurate. The original keeps `5`.

- **Singleton loaded at first request, not at startup.** The first audio upload will be slow (~2-10 s) while the model loads. On Railway/Heroku this may cause a timeout if the first request has a very short deadline. Consider warming up the model in a startup event: `app.add_event_handler("startup", _get_whisper_model)`.

- **SigV4 is required for many S3 regions.** Without `config=BotoConfig(signature_version="s3v4")`, boto3 defaults to SigV2 which is rejected by us-east-2 and all newer regions.

### Adaptations for different stacks

| Scenario | Change |
|----------|--------|
| **No AWS / local dev** | Use `LocalStorage` adapter — saves files to disk, serves via `StaticFiles`. |
| **OpenAI Whisper API** | Replace `_get_whisper_model()` with an `openai.Audio.transcribe()` call. Same interface — return `{"text": ..., "language": ..., "duration_seconds": ...}`. |
| **PostgreSQL instead of Firestore** | Add a `voice_records` table with columns matching `VoiceRecord`. Use `asyncpg` or SQLAlchemy. |
| **React instead of Svelte** | `MediaRecorder` API is identical. Use `fetch` with `FormData`. The `video/mp4` gotcha applies regardless of framework. |
| **Django instead of FastAPI** | Implement as a Django view using `request.FILES["audio"]`. The Whisper and S3 logic is framework-agnostic. |
