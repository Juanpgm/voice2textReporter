"""
Abstract storage adapter.

Concrete implementations must satisfy this interface so the rest of the
module never depends on a specific backend.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class StoredFile:
    """Result of a successful upload."""

    key: str           # backend-specific path / S3 key
    url: str           # publicly accessible or presigned URL
    size_bytes: int


class BaseStorage(ABC):
    """Interface every storage backend must implement."""

    @abstractmethod
    def upload(
        self,
        data: bytes,
        key: str,
        content_type: str,
        compress: bool = True,
    ) -> StoredFile:
        """
        Persist *data* at *key*.

        Parameters
        ----------
        data:         Raw bytes (audio content).
        key:          Target path / object key.
        content_type: MIME type of the original audio file.
        compress:     Whether to apply gzip compression before writing.

        Returns
        -------
        StoredFile with the final key and a URL the client can use.
        """

    @abstractmethod
    def delete(self, key: str) -> None:
        """Remove the object identified by *key*. No-op if not found."""

    @abstractmethod
    def presigned_url(self, key: str, expiration: int = 3600) -> Optional[str]:
        """Return a time-limited download URL (or the permanent URL for local)."""
