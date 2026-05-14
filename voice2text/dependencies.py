"""
Dependency-injection factories.

Called once at startup (via FastAPI lifespan or on first request).
Returns the configured storage and repository instances.
"""
from __future__ import annotations

from functools import lru_cache

from .config import REPO_BACKEND, STORAGE_BACKEND
from .repository.base import BaseRepository
from .storage.base import BaseStorage


@lru_cache(maxsize=1)
def get_storage() -> BaseStorage:
    if STORAGE_BACKEND == "s3":
        from .storage.s3_storage import S3Storage
        return S3Storage()
    from .storage.local_storage import LocalStorage
    return LocalStorage()


@lru_cache(maxsize=1)
def get_repository() -> BaseRepository:
    if REPO_BACKEND == "firebase":
        from .repository.firebase_repo import FirebaseRepository
        return FirebaseRepository()
    from .repository.json_repo import JsonRepository
    return JsonRepository()
