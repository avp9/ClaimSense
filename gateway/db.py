"""The gateway's tables: its audit log and the people who can sign in."""
from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from common.db import AuditColumns, UTCDateTime, session_factory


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


def make_session_factory(database_url: str) -> sessionmaker:
    return session_factory(database_url, Base)
