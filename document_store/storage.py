"""Local file storage (swap for S3 later). Paths are generated here, never taken from a request."""
import hashlib
from pathlib import Path

EXTENSIONS = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg",
              "text/plain": ".txt"}


def save(files_dir: Path, claim_id: str, document_id: str, mime_type: str,
         content: bytes) -> str:
    relative = f"{claim_id}/{document_id}{EXTENSIONS[mime_type]}"
    path = files_dir / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return relative


def load(files_dir: Path, relative: str, sha256: str) -> bytes | None:
    """Returns None if the file is missing, outside the store, or has been altered."""
    root = files_dir.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None
    content = path.read_bytes()
    return content if hashlib.sha256(content).hexdigest() == sha256 else None
