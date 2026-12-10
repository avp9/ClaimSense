"""Token settings shared by every service."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
JWT_ALGORITHM = "HS256"
JWT_ISSUER = "claimsense-dev"
JWT_AUDIENCE = "claimsense"  # one audience: a user's token works on every ClaimSense service


def load_secret() -> str:
    secret = os.environ.get("CLAIMS_JWT_SECRET", "")
    if not secret:
        secret_file = BASE_DIR / ".jwt_secret"  # written by the start scripts, gitignored
        if secret_file.exists():
            secret = secret_file.read_text().strip()
    if len(secret) < 32:
        raise RuntimeError(
            "Set CLAIMS_JWT_SECRET (32+ characters), or run ./start.sh once to create one."
        )
    return secret
