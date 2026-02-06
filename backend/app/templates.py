from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from .storage import TEMPLATES_DIR, ensure_storage

DEFAULT_TEMPLATE = {
    "id": "default",
    "name": "Default Template",
    "subject": "Hello {{name}}",
    "html": "<p>Hi {{name}},</p><p>I hope you're well. I wanted to reach out about opportunities at {{company}}.</p><p>Best,<br/>Your Name</p>",
}


def ensure_default_template() -> None:
    ensure_storage()
    path = TEMPLATES_DIR / "default.json"
    if not path.exists():
        payload = {**DEFAULT_TEMPLATE, "updated_at": datetime.utcnow().isoformat()}
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def list_templates() -> list[dict]:
    ensure_default_template()
    templates: list[dict] = []
    for file in TEMPLATES_DIR.glob("*.json"):
        try:
            templates.append(json.loads(file.read_text(encoding="utf-8")))
        except Exception:
            continue
    return sorted(templates, key=lambda t: t.get("name", ""))


def get_template(template_id: str) -> Optional[dict]:
    path = TEMPLATES_DIR / f"{template_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_template(payload: dict) -> dict:
    ensure_storage()
    template_id = payload.get("id") or str(uuid.uuid4())
    template = {
        "id": template_id,
        "name": payload.get("name", "Untitled Template"),
        "subject": payload.get("subject", ""),
        "html": payload.get("html", ""),
        "updated_at": datetime.utcnow().isoformat(),
    }
    path = TEMPLATES_DIR / f"{template_id}.json"
    path.write_text(json.dumps(template, indent=2), encoding="utf-8")
    return template


def delete_template(template_id: str) -> bool:
    path = TEMPLATES_DIR / f"{template_id}.json"
    if path.exists():
        path.unlink()
        return True
    return False
