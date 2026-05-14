# Contributing

Thank you for your interest in contributing to `voice2textReporter`!

---

## Development Setup

```bash
git clone https://github.com/Juanpgm/voice2textReporter.git
cd voice2textReporter

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
pip install pytest httpx pytest-asyncio

cp .env.example .env
```

---

## Running Tests

```bash
pytest tests/ -v
```

Tests mock `faster-whisper` — no model download required.

---

## Project Structure

```
voice2text/           ← The module (edit here for features)
  config.py           ← All env vars — add new ones here first
  models.py           ← Pydantic models — data contract
  transcriber.py      ← Whisper logic
  router.py           ← FastAPI endpoints
  storage/            ← Storage backends
  repository/         ← Repository backends
  dependencies.py     ← DI factories

app/main.py           ← Example app (not the module)
tests/                ← Test suite
docs/                 ← Documentation
```

---

## Adding a New Storage Backend

1. Create `voice2text/storage/my_backend.py` implementing `BaseStorage`.
2. Add the new backend key to `get_storage()` in `voice2text/dependencies.py`.
3. Document the new env vars in `docs/CONFIGURATION.md` and `docs/BACKENDS.md`.
4. Add tests in `tests/`.

See [docs/BACKENDS.md](docs/BACKENDS.md) for a full walkthrough.

---

## Adding a New Repository Backend

1. Create `voice2text/repository/my_repo.py` implementing `BaseRepository`.
2. Add the new backend key to `get_repository()` in `voice2text/dependencies.py`.
3. Document new env vars in `docs/CONFIGURATION.md`.
4. Add tests.

---

## Code Style

- Python 3.11+ syntax.
- Type hints on all public functions.
- `from __future__ import annotations` at the top of every file.
- No external formatting tools enforced — follow the existing style.

---

## Pull Requests

1. Fork the repo and create a branch: `git checkout -b feat/my-feature`
2. Make your changes with tests.
3. Ensure all tests pass: `pytest tests/ -v`
4. Open a PR against `main`.

---

## Reporting Issues

Open a GitHub Issue with:
- Python version
- OS
- `STORAGE_BACKEND` and `REPO_BACKEND` values
- Full error traceback
