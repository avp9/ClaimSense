"""The gateway's tables: its audit log and the people who can sign in."""
from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from common.db import AuditColumns, UTCDateTime, session_factory, utcnow


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime}


class AuditRow(AuditColumns, Base):
    pass


class UserRow(Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(64), primary_key=True)  # lower case
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(200))


class RequestRow(Base):
    """One request to the gateway, for the Operations page. The route has no claim ID in it."""
    __tablename__ = "request_metrics"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    method: Mapped[str] = mapped_column(String(10))
    route: Mapped[str] = mapped_column(String(100))
    status: Mapped[int]
    duration_ms: Mapped[int]


class ReviewRow(Base):
    """What one AI review cost and how it ended. Reported by the pipeline."""
    __tablename__ = "review_metrics"
    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)  # makes a resend harmless
    at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    claim_id: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(64))
    duration_ms: Mapped[int]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    redrafts: Mapped[int]
    fallback: Mapped[bool]


class AlarmRow(Base):
    """Kept after it clears: the history is the record of an incident."""
    __tablename__ = "alarms"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str] = mapped_column(String(200))
    raised_at: Mapped[datetime] = mapped_column(default=utcnow)
    cleared_at: Mapped[datetime | None]


def make_session_factory(database_url: str) -> sessionmaker:
    return session_factory(database_url, Base)
