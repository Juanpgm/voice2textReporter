"""
Local filesystem storage adapter.

Useful for development, self-hosted deployments, or any project that
does not want to depend on AWS. Files are stored under LOCAL_STORAGE_DIR
and served via a static-files mount (handled by the example app).
"""
from __future__ import annotations

import gzip
import os
from typing import Optional

from ..config import LOCAL_STORAGE_DIR
from .base import BaseStorage, StoredFile


class LocalStorage(BaseStorage):
    """Stores audio files on the local filesystem."""

    def __init__(self, base_dir: str = LOCAL_STORAGE_DIR) -> None:
        self._base = base_dir
        os.makedirs(self._base, exist_ok=True)

    # ------------------------------------------------------------------
    def upload(
        self,
        data: bytes,
        key: str,
        content_type: str,
        compress: bool = True,
    ) -> StoredFile:
        body = data
        if compress and not key.endswith(".gz"):
            body = gzip.compress(data)
            key = key + ".gz"

        full_path = os.path.join(self._base, key)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        with open(full_path, "wb") as fh:
            fh.write(body)

        # Expose a relative URL that works with the static-files mount.
        url = f"/audio/{key}"
        print(f"[local] Saved: {full_path}")
        return StoredFile(key=key, url=url, size_bytes=len(body))

    # ------------------------------------------------------------------
    def delete(self, key: str) -> None:
        full_path = os.path.join(self._base, key)
        try:
            os.remove(full_path)
        except FileNotFoundError:
            pass

    # ------------------------------------------------------------------
    def presigned_url(self, key: str, expiration: int = 3600) -> Optional[str]:
        # Local storage has no concept of expiry — return the static URL.
        return f"/audio/{key}"
