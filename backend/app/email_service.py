from __future__ import annotations

import base64
import hashlib
import os
import time
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Optional
import re

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from .storage import OUTBOX_DIR

SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
]

_last_sent_ts: float = 0.0


def render_template(subject: str, html: str, variables: dict) -> tuple[str, str]:
    def replace(match: re.Match) -> str:
        key = match.group(1).strip()
        return str(variables.get(key, ""))

    pattern = re.compile(r"{{\s*([^}]+)\s*}}")
    rendered_subject = pattern.sub(replace, subject)
    rendered_html = pattern.sub(replace, html)
    return rendered_subject, rendered_html


def build_message(to_email: str, subject: str, html: str, from_email: str, resume_path: Optional[Path]) -> MIMEMultipart:
    message = MIMEMultipart()
    message["to"] = to_email
    message["from"] = from_email
    message["subject"] = subject
    message.attach(MIMEText(html, "html"))

    if resume_path and resume_path.exists():
        with resume_path.open("rb") as f:
            part = MIMEApplication(f.read(), Name=resume_path.name)
        part["Content-Disposition"] = f"attachment; filename=\"{resume_path.name}\""
        message.attach(part)

    return message


def encode_message(message: MIMEMultipart) -> dict:
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
    return {"raw": raw}


def get_gmail_service() -> Optional[object]:
    creds_path = os.getenv("OUTREACHPAL_GMAIL_CREDENTIALS_PATH")
    token_path = os.getenv("OUTREACHPAL_GMAIL_TOKEN_PATH", "token.json")

    if not creds_path:
        return None

    creds: Optional[Credentials] = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(creds_path):
                return None
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def create_gmail_draft(service: object, user_id: str, message: MIMEMultipart) -> dict:
    encoded = encode_message(message)
    result = service.users().drafts().create(userId=user_id, body={"message": encoded}).execute()
    return {"id": result.get("id"), "threadId": result.get("message", {}).get("threadId")}


def send_gmail_message(service: object, user_id: str, message: MIMEMultipart) -> dict:
    encoded = encode_message(message)
    result = service.users().messages().send(userId=user_id, body=encoded).execute()
    return {"id": result.get("id"), "threadId": result.get("threadId")}


def write_local_eml(kind: str, message: MIMEMultipart) -> dict:
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{kind}_{int(time.time() * 1000)}.eml"
    path = OUTBOX_DIR / filename
    path.write_text(message.as_string(), encoding="utf-8")
    return {"path": str(path)}


def compute_hash(to_email: str, subject: str, html: str) -> str:
    payload = f"{to_email}|{subject}|{html}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def enforce_rate_limit(rate_limit_seconds: int) -> None:
    global _last_sent_ts
    now = time.time()
    delta = now - _last_sent_ts
    if delta < rate_limit_seconds:
        time.sleep(rate_limit_seconds - delta)
    _last_sent_ts = time.time()
