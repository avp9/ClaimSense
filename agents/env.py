"""Read model and tracing settings from .env. Real environment variables take precedence.

Only the agent command line uses this. Values are never printed.
"""
import os
from pathlib import Path

from common.config import BASE_DIR

NAMES = {"OPENAI_API_KEY", "LANGSMITH_API_KEY", "LANGSMITH_ENDPOINT", "LANGSMITH_PROJECT",
         "CLAIMSENSE_MODEL", "CLAIMSENSE_PROVIDER", "OPENROUTER_API_KEY"}


def load_env(path: Path = BASE_DIR / ".env") -> None:
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        name, separator, value = line.strip().removeprefix("export ").partition("=")
        value = value.strip().strip("\"'")
        if separator and name.strip() in NAMES and value:
            os.environ.setdefault(name.strip(), value)
