"""Keys that identify the calling service. The user's token still decides what they may see."""
import os

from .config import BASE_DIR

HEADER = "X-Service-Key"
UNKNOWN_CALLER = "unknown_caller"


def load_service_key(caller: str) -> str:
    key = os.environ.get(f"{caller.upper()}_SERVICE_KEY", "")
    if not key:
        key_file = BASE_DIR / f".service_key_{caller}"  # written by the start scripts, gitignored
        if key_file.exists():
            key = key_file.read_text().strip()
    if len(key) < 32:
        raise RuntimeError(f"No service key for '{caller}'. Start with ./start_all.sh once.")
    return key
