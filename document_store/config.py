"""Settings, read from environment variables."""
import os
from dataclasses import dataclass
from pathlib import Path

from common.config import BASE_DIR, load_secret
from common.service_keys import load_service_key


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    files_dir: Path
    claims_url: str
    gateway_key: str  # the only caller allowed in
    own_key: str      # sent when asking ClaimsManagement about access


def load_settings() -> Settings:
    return Settings(
        database_url=os.environ.get("DOCUMENTS_DATABASE_URL",
                                    f"sqlite:///{BASE_DIR / 'documents.db'}"),
        jwt_secret=load_secret(),
        files_dir=Path(os.environ.get("DOCUMENTS_DIR", BASE_DIR / "document_files")),
        claims_url=os.environ.get("CLAIMS_URL", "http://127.0.0.1:8001"),
        gateway_key=load_service_key("gateway"),
        own_key=load_service_key("documents"),
    )
