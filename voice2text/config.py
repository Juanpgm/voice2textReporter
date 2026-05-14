"""
Configuration loaded from environment variables.
All settings have safe defaults so the module works out-of-the-box with local storage.
"""
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def _get_timezone() -> ZoneInfo:
    tz_name = os.getenv("VOICE2TEXT_TIMEZONE", "UTC")
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError):
        return ZoneInfo("UTC")


# ── Whisper ────────────────────────────────────────────────────────────────────
WHISPER_MODEL_SIZE: str = os.getenv("WHISPER_MODEL_SIZE", "base")
WHISPER_LANGUAGE: str = os.getenv("WHISPER_LANGUAGE", "es")
WHISPER_BEAM_SIZE: int = int(os.getenv("WHISPER_BEAM_SIZE", "5"))
WHISPER_DEVICE: str = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

# ── Storage backend ─────────────────────────────────────────────────────────────
# Accepted values: "local" | "s3"
STORAGE_BACKEND: str = os.getenv("STORAGE_BACKEND", "local").lower()

# Local storage
LOCAL_STORAGE_DIR: str = os.getenv("LOCAL_STORAGE_DIR", "voice2text_uploads")

# AWS S3
AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET_NAME: str = os.getenv("S3_BUCKET_NAME", "voice2text-recordings")
S3_PREFIX: str = os.getenv("S3_PREFIX", "recordings")
S3_PRESIGNED_URL_EXPIRATION: int = int(
    os.getenv("S3_PRESIGNED_URL_EXPIRATION", "3600")
)

# ── Repository backend ──────────────────────────────────────────────────────────
# Accepted values: "json" | "firebase"
REPO_BACKEND: str = os.getenv("REPO_BACKEND", "json").lower()

# JSON file repository
JSON_DB_PATH: str = os.getenv("JSON_DB_PATH", "voice2text_records.json")

# Firebase / Firestore
FIREBASE_CREDENTIALS_PATH: str = os.getenv("FIREBASE_CREDENTIALS_PATH", "")
FIRESTORE_COLLECTION: str = os.getenv("FIRESTORE_COLLECTION", "voice_records")

# ── Compression ─────────────────────────────────────────────────────────────────
COMPRESS_AUDIO: bool = os.getenv("COMPRESS_AUDIO", "true").lower() == "true"

# ── Timezone ────────────────────────────────────────────────────────────────────
TIMEZONE: ZoneInfo = _get_timezone()

# ── CORS ────────────────────────────────────────────────────────────────────────
CORS_ORIGINS: list[str] = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "*").split(",")
    if o.strip()
]
