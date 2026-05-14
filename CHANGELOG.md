# Changelog

All notable changes to this project will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [1.0.0] — 2026-05-14

### Added

- `voice2text/` — plug-and-play FastAPI `APIRouter` module
- Local transcription via `faster-whisper ≥ 1.0.0` (no API key, no cost)
- `POST /records` — upload audio → transcribe → save
- `GET /records` — list all records (newest first)
- `GET /records/{record_id}` — retrieve single record
- `DELETE /records/{record_id}` — delete record + audio file
- `GET /health` — lightweight health check
- Storage backends: `LocalStorage` (filesystem) and `S3Storage` (AWS S3 with gzip + presigned URLs)
- Repository backends: `JsonRepository` (thread-safe JSON file) and `FirebaseRepository` (Firestore)
- Ports & adapters pattern — swap backends via env vars (`STORAGE_BACKEND`, `REPO_BACKEND`)
- iOS Safari support — `video/mp4` MIME type accepted for voice notes
- gzip compression of audio before upload (`COMPRESS_AUDIO=true` default)
- Configurable timezone for `created_at` timestamps (`VOICE2TEXT_TIMEZONE`)
- `app/main.py` — standalone runnable example application
- `tests/test_transcriber.py` — unit tests with mocked faster-whisper
- `tests/test_router.py` — integration tests with `TestClient`
- `.env.example` — full environment variable reference
- `docs/QUICKSTART.md` — step-by-step setup guide
- `docs/INTEGRATION.md` — how to import the module into any FastAPI project
- `docs/API_REFERENCE.md` — complete endpoint reference
- `docs/CONFIGURATION.md` — all environment variables explained
- `docs/BACKENDS.md` — storage and repository backend guide with extension examples
- `reverse-engineering-voice-transcription.md` — full RE analysis of the original api-catatrack feature

### Technical notes

- Whisper singleton loaded lazily on first request (`_get_whisper_model()`)
- Audio bytes written to `NamedTemporaryFile` (faster-whisper requires a file path)
- Transcription happens before gzip compression (gzip output cannot be transcribed)
- Storage failure is non-fatal: transcript is saved even if audio upload fails
- `@lru_cache(maxsize=1)` on dependency factories — single instance per process
- SigV4 signing enforced for boto3 S3 client (required by most AWS regions)
