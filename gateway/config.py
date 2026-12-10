"""Settings, read from environment variables."""
import os
from dataclasses import dataclass

from common.config import BASE_DIR, load_secret
from common.service_keys import load_service_key


@dataclass(frozen=True)
class Settings:
    database_url: str  # audit log only; the gateway stores no claim data
    jwt_secret: str
    service_key: str
    claims_url: str
    documents_url: str
    policy_url: str


def load_settings() -> Settings:
    return Settings(
        database_url=os.environ.get("GATEWAY_DATABASE_URL", f"sqlite:///{BASE_DIR / 'gateway.db'}"),
        jwt_secret=load_secret(),
        service_key=load_service_key("gateway"),
        claims_url=os.environ.get("CLAIMS_URL", "http://127.0.0.1:8001"),
        documents_url=os.environ.get("DOCUMENTS_URL", "http://127.0.0.1:8002"),
        policy_url=os.environ.get("POLICY_URL", "http://127.0.0.1:8003"),
    )
