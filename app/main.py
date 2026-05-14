"""
Standalone example application.

Run:
    uvicorn app.main:app --reload

Static audio files (when using local storage) are served at /audio/<key>.
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from voice2text import router
from voice2text.config import CORS_ORIGINS, LOCAL_STORAGE_DIR, STORAGE_BACKEND

app = FastAPI(
    title="voice2textReporter",
    version="1.0.0",
    description="Generic voice-note → transcription → storage module.",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for local storage backend so audio URLs resolve.
if STORAGE_BACKEND == "local":
    os.makedirs(LOCAL_STORAGE_DIR, exist_ok=True)
    app.mount("/audio", StaticFiles(directory=LOCAL_STORAGE_DIR), name="audio")

app.include_router(router, prefix="/voice")


@app.get("/", include_in_schema=False)
async def root():
    return {"message": "voice2textReporter — see /docs for API reference."}
