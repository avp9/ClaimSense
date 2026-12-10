"""The gateway's only table: its audit log."""
from datetime import datetime

from sqlalchemy.orm import DeclarativeBase, sessionmaker

from common.db import AuditColumns, UTCDateTime, session_factory


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime}


class AuditRow(AuditColumns, Base):
    pass


def make_session_factory(database_url: str) -> sessionmaker:
    return session_factory(database_url, Base)
