"""Load synthetic documents. Safe to run repeatedly.

    python3 -m document_store.seed
"""
import base64
import hashlib
from datetime import date, datetime, timezone
from pathlib import Path

from . import storage
from .config import load_settings
from .db import DocumentRow, make_session_factory

# A 1x1 PNG standing in for a damage photo.
PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJ"
    "RU5ErkJggg==")

# (document_id, claim_id, kind, document_date, mime_type, content)
DOCUMENTS = [
    ("DOC-2822-01", "CLM-2024-2822", "repair_estimate", date(2024, 2, 1), "text/plain",
     b"SYNTHETIC. Estimate: tires, rim, control arm. Total $3,100.00."),
    # Contradicts the claim: the claim reports no injury, and the pain predates the incident.
    ("DOC-2822-02", "CLM-2024-2822", "medical_note", date(2024, 2, 2), "text/plain",
     b"SYNTHETIC. Patient reports neck pain beginning before 31 Jan. No acute findings."),
    ("DOC-3001-01", "CLM-2024-3001", "police_report", date(2024, 3, 4), "text/plain",
     b"SYNTHETIC. Rear-end collision at a red light. Other driver cited."),
    ("DOC-3001-02", "CLM-2024-3001", "photo", date(2024, 3, 4), "image/png", PHOTO),
    ("DOC-3001-03", "CLM-2024-3001", "repair_estimate", date(2024, 3, 5), "text/plain",
     b"SYNTHETIC. Estimate: rear bumper, tail light. Total $1,800.00."),
    ("DOC-3002-01", "CLM-2024-3002", "photo", date(2024, 4, 10), "image/png", PHOTO),
]


def seed(sessions, files_dir: Path) -> int:
    added = 0
    with sessions.begin() as session:
        for document_id, claim_id, kind, dated, mime_type, content in DOCUMENTS:
            relative = storage.save(files_dir, claim_id, document_id, mime_type, content)
            if session.get(DocumentRow, document_id):
                continue
            session.add(DocumentRow(
                document_id=document_id, claim_id=claim_id, kind=kind, document_date=dated,
                uploaded_at=datetime(dated.year, dated.month, dated.day, 12, tzinfo=timezone.utc),
                mime_type=mime_type, size_bytes=len(content),
                sha256=hashlib.sha256(content).hexdigest(), file_path=relative))
            added += 1
    return added


if __name__ == "__main__":
    settings = load_settings()
    from . import demo

    sessions = make_session_factory(settings.database_url)
    count = seed(sessions, settings.files_dir) + demo.seed(sessions, settings.files_dir)
    print(f"Seeded {count} new document(s).")
