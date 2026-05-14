# Quick Start

Get from zero to a running voice transcription server in under 5 minutes.

---

## Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.11+ | 3.12 recommended |
| ffmpeg | any | Required by faster-whisper for audio decoding |
| pip | 23+ | |

### Install ffmpeg

**Windows:**
```powershell
winget install FFmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu / Debian:**
```bash
sudo apt install ffmpeg
```

Verify: `ffmpeg -version`

---

## Step 1 — Clone the repository

```bash
git clone https://github.com/Juanpgm/voice2textReporter.git
cd voice2textReporter
```

---

## Step 2 — Create a virtual environment

```bash
python -m venv .venv

# Activate
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate
```

---

## Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

> **Note:** `faster-whisper` will download the Whisper model on its first use (~74 MB for `base`).  
> The download happens automatically — no manual action needed.

---

## Step 4 — Configure environment

```bash
cp .env.example .env
```

The defaults in `.env.example` work out of the box for local development:

- Storage backend: **local filesystem** (no AWS credentials needed)
- Repository backend: **JSON file** (no database needed)
- Whisper model: **base** (good quality, ~1 s transcription on modern CPU)

You don't need to change anything to run locally.

---

## Step 5 — Run the server

```bash
uvicorn app.main:app --reload
```

The server starts at **http://localhost:8000**

---

## Step 6 — Test the API

### Using Swagger UI

Open **http://localhost:8000/docs** in your browser.

Find the `POST /voice/records` endpoint, click **Try it out**, upload any audio file,
and click **Execute**. You should see a JSON response with the transcribed text.

### Using curl

```bash
# Record a quick voice note (Linux/macOS) or use any .wav/.mp3 file
curl -X POST http://localhost:8000/voice/records \
  -F "audio=@/path/to/recording.wav" \
  -F "title=My first note" \
  -F "language=es"
```

**Example response:**
```json
{
  "record_id": "a3f8c1d2e4b57890",
  "title": "My first note",
  "text": "Hola, esto es una prueba de transcripción de voz.",
  "language": "es",
  "duration_seconds": 3.8,
  "audio_url": "/audio/recordings/a3f8c1d2e4b57890/audio_abc123.wav",
  "audio_key": "recordings/a3f8c1d2e4b57890/audio_abc123.wav",
  "audio_filename": "recording.wav",
  "created_at": "2026-05-14T10:23:45+00:00",
  "metadata": {}
}
```

### List all records

```bash
curl http://localhost:8000/voice/records
```

### Health check

```bash
curl http://localhost:8000/voice/health
```

---

## Step 7 — Run tests

```bash
pip install pytest httpx
pytest tests/ -v
```

All tests mock `faster-whisper` — no model download required to run the test suite.

---

## What's next?

- **[INTEGRATION.md](INTEGRATION.md)** — how to import this module into your own project
- **[CONFIGURATION.md](CONFIGURATION.md)** — switch to S3, Firebase, or a different Whisper model
- **[API_REFERENCE.md](API_REFERENCE.md)** — full endpoint reference
- **[BACKENDS.md](BACKENDS.md)** — choose the right storage and database backend
