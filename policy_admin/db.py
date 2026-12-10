"""Policy, clause and audit tables. Money is stored in whole cents."""
from datetime import date, datetime

from sqlalchemy import JSON, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from common.db import AuditColumns, UTCDateTime, session_factory


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime}


class PolicyRow(Base):
    __tablename__ = "policies"
    policy_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    status_field: Mapped[str] = mapped_column(String(12))  # advisory only, may be stale
    term_start: Mapped[date]
    term_end: Mapped[date]
    cancelled_on: Mapped[date | None]
    listed_driver_tokens: Mapped[list] = mapped_column(JSON)
    vehicle_value_minor: Mapped[int]
    deductible_minor: Mapped[int]
    coverage_limit_minor: Mapped[int]
    coverages: Mapped[list] = mapped_column(JSON)
    clause_ids: Mapped[list] = mapped_column(JSON)


class ClauseRow(Base):
    __tablename__ = "clauses"
    clause_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    heading: Mapped[str] = mapped_column(String(100))
    text: Mapped[str] = mapped_column(Text)


class AuditRow(AuditColumns, Base):
    pass


def make_session_factory(database_url: str) -> sessionmaker:
    return session_factory(database_url, Base)
