from __future__ import annotations

import csv
import json
import os
from io import BytesIO
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from openpyxl import load_workbook

from .email_service import (
    build_message,
    compute_hash,
    create_gmail_draft,
    enforce_rate_limit,
    get_gmail_service,
    render_template,
    send_gmail_message,
    write_local_eml,
)
from .logger import get_logger
from .models import EmailRequest, EmailResponse, PreviewRequest, TemplateIn
from .storage import (
    OUTBOX_DIR,
    RESUMES_DIR,
    TMP_DIR,
    get_current_resume,
    get_resume_path,
    load_history,
    save_history,
    set_current_resume,
)
from .templates import delete_template, get_template, list_templates, save_template

app = FastAPI(title="OutreachPal")
logger = get_logger()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


def _safe_recipients(recipients: list[dict]) -> list[dict]:
    safe = []
    for r in recipients:
        email = (r.get("email") or "").strip()
        if "@" not in email:
            continue
        safe.append({
            "email": email,
            "name": (r.get("name") or "").strip(),
            "company": (r.get("company") or "").strip(),
            "extra": r.get("extra") or {},
        })
    return safe


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/templates")
def templates_list() -> list[dict]:
    return list_templates()


@app.get("/api/templates/{template_id}")
def template_get(template_id: str) -> dict:
    template = get_template(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template


@app.post("/api/templates")
def template_create(payload: TemplateIn) -> dict:
    return save_template(payload.dict())


@app.put("/api/templates/{template_id}")
def template_update(template_id: str, payload: TemplateIn) -> dict:
    data = payload.dict()
    data["id"] = template_id
    return save_template(data)


@app.delete("/api/templates/{template_id}")
def template_remove(template_id: str) -> dict:
    if delete_template(template_id):
        return {"deleted": True}
    raise HTTPException(status_code=404, detail="Template not found")


@app.get("/api/resume")
def resume_get() -> dict:
    resume = get_current_resume()
    return {"resume": resume}


@app.post("/api/resume")
def resume_upload(file: UploadFile = File(...)) -> dict:
    RESUMES_DIR.mkdir(parents=True, exist_ok=True)
    content = file.file.read()
    filename = file.filename or "resume.pdf"
    path = RESUMES_DIR / filename
    path.write_bytes(content)
    meta = set_current_resume(filename=filename, original_name=file.filename or filename, size=len(content))
    logger.info("Resume uploaded: %s", filename)
    return {"resume": meta}


@app.post("/api/preview")
def preview(payload: PreviewRequest) -> dict:
    template = None
    if payload.template_id:
        template = get_template(payload.template_id)
    subject = payload.subject_override or (template.get("subject") if template else "")
    html = payload.html_override or (template.get("html") if template else "")
    rendered_subject, rendered_html = render_template(subject, html, payload.variables or {})
    return {"subject": rendered_subject, "html": rendered_html}


@app.post("/api/recipients/parse")
async def parse_recipients(file: UploadFile = File(...)) -> dict:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    raw = await file.read()
    filename = file.filename or "upload"
    rows: list[dict[str, Any]] = []
    columns: list[str] = []
    invalid = 0

    if filename.lower().endswith(".csv"):
        text = raw.decode("utf-8", errors="ignore")
        reader = csv.DictReader(text.splitlines())
        columns = reader.fieldnames or []
        for row in reader:
            rows.append(row)
    else:
        wb = load_workbook(BytesIO(raw), read_only=True)
        sheet = wb.active
        data = list(sheet.values)
        if data:
            columns = [str(c) for c in data[0]]
            for row in data[1:]:
                rows.append({columns[i]: row[i] for i in range(len(columns))})

    cleaned = []
    seen = set()
    for row in rows:
        email = str(row.get("email") or row.get("Email") or row.get("E-mail") or "").strip()
        if "@" not in email:
            invalid += 1
            continue
        if email in seen:
            continue
        seen.add(email)
        cleaned.append(row)

    return {"columns": columns, "rows": cleaned[:200], "invalid": invalid, "duplicates": max(0, len(rows) - len(cleaned) - invalid)}


@app.post("/api/emails/draft", response_model=EmailResponse)
def emails_draft(payload: EmailRequest) -> EmailResponse:
    return _process_emails(payload, mode="draft")


@app.post("/api/emails/send", response_model=EmailResponse)
def emails_send(payload: EmailRequest) -> EmailResponse:
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Send confirmation required")
    return _process_emails(payload, mode="send")


@app.get("/api/logs")
def logs() -> dict:
    log_path = (OUTBOX_DIR.parent / "logs" / "outreach.log")
    if not log_path.exists():
        return {"lines": []}
    lines = log_path.read_text(encoding="utf-8").splitlines()[-200:]
    return {"lines": lines}


def _process_emails(payload: EmailRequest, mode: str) -> EmailResponse:
    template = get_template(payload.template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    subject = payload.subject_override or template.get("subject", "")
    html = payload.html_override or template.get("html", "")

    recipients = _safe_recipients([r.dict() for r in payload.recipients])
    if not recipients:
        raise HTTPException(status_code=400, detail="No valid recipients")

    resume_path = get_resume_path() if payload.attach_resume else None
    history = load_history()
    created = 0
    duplicates = 0
    skipped = 0
    items: list[dict] = []

    service = get_gmail_service()
    user_id = os.getenv("OUTREACHPAL_GMAIL_USER", "me")
    sender_email = os.getenv("OUTREACHPAL_SENDER_EMAIL", "me")
    rate_limit_seconds = int(os.getenv("OUTREACHPAL_RATE_LIMIT_SECONDS", "2"))

    for recipient in recipients:
        variables = {"name": recipient.get("name", ""), "company": recipient.get("company", ""), **recipient.get("extra", {})}
        rendered_subject, rendered_html = render_template(subject, html, variables)
        hash_value = compute_hash(recipient["email"], rendered_subject, rendered_html)
        if hash_value in history:
            duplicates += 1
            continue

        message = build_message(recipient["email"], rendered_subject, rendered_html, sender_email, resume_path)

        if mode == "draft":
            if service:
                result = create_gmail_draft(service, user_id, message)
                items.append({"email": recipient["email"], "draft": result})
            else:
                result = write_local_eml("draft", message)
                items.append({"email": recipient["email"], "draft": result})
            created += 1
        else:
            enforce_rate_limit(rate_limit_seconds)
            if service:
                result = send_gmail_message(service, user_id, message)
                items.append({"email": recipient["email"], "sent": result})
            else:
                result = write_local_eml("send", message)
                items.append({"email": recipient["email"], "sent": result})
            created += 1

        history.add(hash_value)
        logger.info("%s email for %s", mode.capitalize(), recipient["email"])

    save_history(history)
    return EmailResponse(
        created=created,
        skipped=skipped,
        duplicates=duplicates,
        message=f"{mode.capitalize()} complete",
        items=items,
    )
