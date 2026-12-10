"""API response models."""
from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel


class DocumentKind(str, Enum):
    POLICE_REPORT = "police_report"
    PHOTO = "photo"
    REPAIR_ESTIMATE = "repair_estimate"
    MEDICAL_NOTE = "medical_note"


class DocumentRef(BaseModel):
    document_id: str
    claim_id: str
    kind: DocumentKind
    uploaded_at: datetime
    mime_type: str
    size_bytes: int
    document_date: date | None
    sha256: str


class DocumentList(BaseModel):
    claim_id: str
    documents: list[DocumentRef]
    missing: list[DocumentKind]


class MissingItem(BaseModel):
    claim_id: str
    claim_status: str
    missing: list[DocumentKind]


class MissingReport(BaseModel):
    claims_checked: int
    items: list[MissingItem]
