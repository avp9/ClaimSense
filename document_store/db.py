"""Document metadata and audit tables. File contents live on disk (see storage.py)."""
from datetime import date, datetime

from sqlalchemy import String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from common.db import AuditColumns, UTCDateTime, session_factory


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime}


class DocumentRow(Base):
    __tablename__ = "documents"
    document_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    claim_id: Mapped[str] = mapped_column(String(20), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    uploaded_at: Mapped[datetime]
    mime_type: Mapped[str] = mapped_column(String(60))
    size_bytes: Mapped[int]
    document_date: Mapped[date | None]
    sha256: Mapped[str] = mapped_column(String(64))
    file_path: Mapped[str] = mapped_column(String(200))  # relative to files_dir


class AuditRow(AuditColumns, Base):
    pass


def make_session_factory(database_url: str) -> sessionmaker:
    return session_factory(database_url, Base)
