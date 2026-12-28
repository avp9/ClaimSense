"""SQLAlchemy tables and session factory. Works with SQLite and PostgreSQL."""
from datetime import date, datetime

from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint, inspect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from common.db import AuditColumns, UTCDateTime, session_factory, utcnow


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime}


class ClaimRow(Base):
    __tablename__ = "claims"
    claim_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    policy_id: Mapped[str] = mapped_column(String(20))
    claimant_token: Mapped[str] = mapped_column(String(20))
    repair_estimate_minor: Mapped[int | None]  # whole cents
    claim_date: Mapped[date]
    incident_details: Mapped[dict] = mapped_column(JSON)
    claim_status: Mapped[str] = mapped_column(String(20))


class ClaimAccessRow(Base):
    """Which user may see which claim. Held server side, never taken from the token."""
    __tablename__ = "claim_access"
    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), primary_key=True)


class ClaimHistoryRow(Base):
    """Append-only."""
    __tablename__ = "claim_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), index=True)
    occurred_at: Mapped[datetime]
    actor: Mapped[str] = mapped_column(String(64))
    event: Mapped[str] = mapped_column(Text)


class AdjusterDecisionRow(Base):
    __tablename__ = "adjuster_decisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), index=True)
    adjuster_id: Mapped[str] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String(10))
    reasoning: Mapped[str] = mapped_column(Text)
    decided_at: Mapped[datetime]


class AgentRecommendationRow(Base):
    __tablename__ = "agent_recommendations"
    __table_args__ = (UniqueConstraint("claim_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), index=True)
    version: Mapped[int]
    outcome: Mapped[str] = mapped_column(String(10))
    reasoning: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSON)
    produced_by: Mapped[str] = mapped_column(String(30))
    confidence: Mapped[str] = mapped_column(String(10))
    written_by: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str | None] = mapped_column(String(64))
    trace_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime]


class IdempotencyRow(Base):
    __tablename__ = "idempotency_keys"
    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    response: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class ClaimantRow(Base):
    """Personal data, kept apart from claims so it never reaches a model (D-026). All invented."""
    __tablename__ = "claimants"
    claimant_token: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(30))
    address: Mapped[str] = mapped_column(String(200))


class PaymentRow(Base):
    __tablename__ = "payments"
    payment_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), index=True)
    amount_minor: Mapped[int]
    status: Mapped[str] = mapped_column(String(10))  # pending or paid
    paid_on: Mapped[date | None]


class FraudFlagRow(Base):
    __tablename__ = "fraud_flags"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), index=True)
    status: Mapped[str] = mapped_column(String(10))  # open or cleared
    reason: Mapped[str] = mapped_column(Text)
    raised_by: Mapped[str] = mapped_column(String(64))
    raised_at: Mapped[datetime]


class AuditRow(AuditColumns, Base):
    pass


def make_session_factory(database_url: str) -> sessionmaker:
    sessions = session_factory(database_url, Base)
    tables = inspect(sessions.kw["bind"])
    columns = {c["name"] for table in ("claims", "agent_recommendations")
               for c in tables.get_columns(table)}
    if not {"policy_id", "claimant_token", "repair_estimate_minor", "model_name", "trace_id"} <= columns:  # no migrations yet: say what to do instead of failing later
        raise RuntimeError(
            "This claims database was created before new fields were added. "
            "Move it aside (for example: mv claims.db claims.db.bak) and start again.")
    return sessions
