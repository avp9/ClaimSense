"""Invented documents for the demo claims."""
import hashlib
from pathlib import Path

from common import demo_data

from . import storage
from .db import DocumentRow
from .seed import PHOTO


def seed(sessions, files_dir: Path) -> int:
    added = 0
    with sessions.begin() as session:
        for c in demo_data.claims():
            for index, (kind, text) in enumerate(c["documents"], 1):
                document_id = f"DOC-{1000 + c['number']}-{index:02d}"
                if session.get(DocumentRow, document_id):
                    continue
                content = PHOTO if text is None else text.encode()
                mime = "image/png" if text is None else "text/plain"
                session.add(DocumentRow(
                    document_id=document_id, claim_id=c["claim_id"], kind=kind,
                    document_date=c["filed"], uploaded_at=demo_data.at(c["filed"]), mime_type=mime,
                    size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(),
                    file_path=storage.save(files_dir, c["claim_id"], document_id, mime, content)))
                added += 1
    return added
