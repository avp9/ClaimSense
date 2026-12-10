"""Settings, read from environment variables."""
import os
from dataclasses import dataclass

from common.config import BASE_DIR, load_secret
from common.service_keys import load_service_key


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    service_keys: dict[str, str]  # allowed callers


def load_settings() -> Settings:
    url = os.environ.get("DATABASE_URL", f"sqlite:///{BASE_DIR / 'claims.db'}")
    keys = {name: load_service_key(name) for name in ("gateway", "documents", "policy")}
    return Settings(database_url=url, jwt_secret=load_secret(), service_keys=keys)
