from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parents[1]
STORAGE_DIR = BASE_DIR / "storage"
TEMPLATES_DIR = STORAGE_DIR / "templates"
RESUMES_DIR = STORAGE_DIR / "resumes"
LOGS_DIR = STORAGE_DIR / "logs"
OUTBOX_DIR = STORAGE_DIR / "outbox"
TMP_DIR = STORAGE_DIR / "tmp"
HISTORY_FILE = STORAGE_DIR / "history.json"
RESUME_META_FILE = STORAGE_DIR / "resume.json"


def ensure_storage() -> None:
    for path in [TEMPLATES_DIR, RESUMES_DIR, LOGS_DIR, OUTBOX_DIR, TMP_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def get_current_resume() -> Optional[dict]:
    if not RESUME_META_FILE.exists():
        return None
    try:
        return json.loads(RESUME_META_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def set_current_resume(filename: str, original_name: str, size: int) -> dict:
    payload = {
        "filename": filename,
        "original_name": original_name,
        "size": size,
    }
    RESUME_META_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def get_resume_path() -> Optional[Path]:
    info = get_current_resume()
    if not info:
        return None
    path = RESUMES_DIR / info["filename"]
    if path.exists():
        return path
    return None


def load_history() -> set[str]:
    if not HISTORY_FILE.exists():
        return set()
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return set(map(str, data))
    except Exception:
        pass
    return set()


def save_history(history: set[str]) -> None:
    HISTORY_FILE.write_text(json.dumps(sorted(history), indent=2), encoding="utf-8")
