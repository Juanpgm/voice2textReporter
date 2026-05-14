# Configuration Reference

All configuration is loaded from environment variables at startup.  
Copy `.env.example` → `.env` and edit as needed.

```bash
cp .env.example .env
```

---

## Whisper (Transcription)

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `WHISPER_MODEL_SIZE` | string | `base` | Whisper model to load. See [Model sizes](#model-sizes). |
| `WHISPER_LANGUAGE` | string | `es` | Default language hint (BCP-47). Auto-detection is used when the `language` form field is not sent, falling back to this value. |
| `WHISPER_BEAM_SIZE` | integer | `5` | Beam search width. Higher = more accurate, slower. `1` for greedy decoding. |
| `WHISPER_DEVICE` | string | `cpu` | `cpu` or `cuda`. Use `cuda` only if a compatible GPU is available. |
| `WHISPER_COMPUTE_TYPE` | string | `int8` | Quantization. `int8` for CPU. `float16` or `float32` for GPU. |

### Model sizes

| `WHISPER_MODEL_SIZE` | Disk | RAM | Approx. speed (CPU) | Accuracy |
|----------------------|------|-----|---------------------|----------|
| `tiny` | 39 MB | ~200 MB | < 0.5 s / 5 s audio | ★★☆☆☆ |
| `base` | 74 MB | ~280 MB | ~1 s / 5 s audio | ★★★☆☆ |
| `small` | 244 MB | ~500 MB | ~3 s / 5 s audio | ★★★★☆ |
| `medium` | 769 MB | ~1.5 GB | ~8 s / 5 s audio | ★★★★★ |
| `large-v2` | 1.5 GB | ~3 GB | ~15 s / 5 s audio | ★★★★★ |
| `large-v3` | 1.5 GB | ~3 GB | ~15 s / 5 s audio | ★★★★★ |

> **Recommendation:** Use `base` for development and `small` or `medium` for production
> Spanish transcription. `large-v3` is best quality but requires a GPU for real-time use.

### Language codes (common)

| Code | Language |
|------|----------|
| `es` | Spanish |
| `en` | English |
| `fr` | French |
| `pt` | Portuguese |
| `de` | German |
| `it` | Italian |
| `zh` | Chinese |
| `ar` | Arabic |

For auto-detection, leave `WHISPER_LANGUAGE` empty and don't send the `language` field.

---

## Storage Backend

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `STORAGE_BACKEND` | string | `local` | `local` or `s3`. Selects the active storage adapter. |
| `COMPRESS_AUDIO` | boolean | `true` | Gzip-compress audio before storing. Reduces size ~40%. |

### Local storage

Active when `STORAGE_BACKEND=local`.

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `LOCAL_STORAGE_DIR` | string | `voice2text_uploads` | Directory where audio files are saved. Created automatically if missing. |

Audio URLs will be relative paths: `/audio/recordings/<key>`.  
You must mount a `StaticFiles` handler at `/audio` — see [INTEGRATION.md](INTEGRATION.md).

### AWS S3

Active when `STORAGE_BACKEND=s3`.

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `AWS_ACCESS_KEY_ID` | string | — | AWS access key. Required. |
| `AWS_SECRET_ACCESS_KEY` | string | — | AWS secret key. Required. |
| `AWS_REGION` | string | `us-east-1` | S3 bucket region. Must match the bucket's region. |
| `S3_BUCKET_NAME` | string | `voice2text-recordings` | Target S3 bucket name. |
| `S3_PREFIX` | string | `recordings` | Object key prefix (acts as a folder inside the bucket). |
| `S3_PRESIGNED_URL_EXPIRATION` | integer | `3600` | Presigned URL TTL in seconds. Default = 1 hour. |

> **Security note:** Never commit your `.env` file. The `.gitignore` already excludes it.  
> Use IAM roles in production instead of long-lived access keys.

#### Minimum IAM policy for S3

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/*"
    }
  ]
}
```

---

## Repository Backend

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `REPO_BACKEND` | string | `json` | `json` or `firebase`. Selects the active repository adapter. |

### JSON file (default)

Active when `REPO_BACKEND=json`.

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `JSON_DB_PATH` | string | `voice2text_records.json` | Path to the JSON database file. Created automatically. |

- Thread-safe (uses `threading.Lock`).
- Zero dependencies beyond the standard library.
- Not suitable for multiple concurrent processes (e.g. `uvicorn --workers 4`). Use Firebase for multi-process deployments.

### Firebase / Firestore

Active when `REPO_BACKEND=firebase`.

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `FIREBASE_CREDENTIALS_PATH` | string | `serviceAccountKey.json` | Path to the Firebase service account JSON file. |
| `FIRESTORE_COLLECTION` | string | `voice_records` | Firestore collection name where records are stored. |

Download the service account key from:  
Firebase Console → Project Settings → Service accounts → Generate new private key

---

## Timezone

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `VOICE2TEXT_TIMEZONE` | string | `UTC` | IANA timezone name for `created_at` timestamps. |

**Examples:**

| Value | Timezone |
|-------|----------|
| `UTC` | Coordinated Universal Time |
| `America/Bogota` | Colombia (UTC-5) |
| `America/New_York` | Eastern US (UTC-5/UTC-4) |
| `America/Mexico_City` | Mexico City (UTC-6/UTC-5) |
| `Europe/Madrid` | Spain (UTC+1/UTC+2) |
| `America/Santiago` | Chile (UTC-4/UTC-3) |

Full list: [IANA Time Zone Database](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones)

---

## CORS

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `CORS_ORIGINS` | string | `*` | Comma-separated list of allowed origins for CORS. |

**Examples:**

```bash
# Development — allow all
CORS_ORIGINS=*

# Production — specific origins
CORS_ORIGINS=https://myapp.com,https://admin.myapp.com
```

> Using `*` in production is a security risk. Always restrict to known origins.

---

## Example `.env` files

### Minimal local development

```bash
WHISPER_MODEL_SIZE=base
WHISPER_LANGUAGE=es
STORAGE_BACKEND=local
REPO_BACKEND=json
```

### Production with S3 + Firebase

```bash
# Whisper
WHISPER_MODEL_SIZE=small
WHISPER_LANGUAGE=es
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8

# Storage
STORAGE_BACKEND=s3
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_REGION=us-east-1
S3_BUCKET_NAME=my-production-bucket
S3_PREFIX=voice-notes
S3_PRESIGNED_URL_EXPIRATION=3600
COMPRESS_AUDIO=true

# Repository
REPO_BACKEND=firebase
FIREBASE_CREDENTIALS_PATH=/secrets/serviceAccountKey.json
FIRESTORE_COLLECTION=voice_records

# Other
VOICE2TEXT_TIMEZONE=America/Bogota
CORS_ORIGINS=https://myapp.com
```
