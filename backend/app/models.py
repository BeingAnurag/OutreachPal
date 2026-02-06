from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel


class TemplateIn(BaseModel):
    id: Optional[str] = None
    name: str
    subject: str
    html: str


class TemplateOut(TemplateIn):
    updated_at: Optional[str] = None


class PreviewRequest(BaseModel):
    template_id: Optional[str] = None
    subject_override: Optional[str] = None
    html_override: Optional[str] = None
    variables: Dict[str, str] = {}


class Recipient(BaseModel):
    email: str
    name: Optional[str] = ""
    company: Optional[str] = ""
    extra: Dict[str, str] = {}


class EmailRequest(BaseModel):
    template_id: str
    recipients: List[Recipient]
    subject_override: Optional[str] = None
    html_override: Optional[str] = None
    attach_resume: bool = True
    confirm: Optional[bool] = None


class EmailResponse(BaseModel):
    created: int
    skipped: int
    duplicates: int
    message: str
    items: List[dict]
