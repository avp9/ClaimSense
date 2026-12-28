"""Create the demo sign-ins. Safe to run repeatedly.

    python3 -m gateway.seed

No password is stored in the code. Each user gets first name plus four random digits, written to `.demo_passwords`
(ignored by git). Edit that file and run this again to change a password; delete it for new ones.
"""
import os
import secrets
from pathlib import Path

from common.config import BASE_DIR

from .config import load_settings
from .db import UserRow, make_session_factory
from .passwords import hash_password, matches

# (email, name, role)
DEMO_USERS = [
    ("IvanIntakeUser@claimsense.com", "Ivan", "intake"),
    ("AliceAdjuster@claimsense.com", "Alice", "adjuster"),
    ("FrankFraudInvestigator@claimsense.com", "Frank", "fraud_investigator"),
    ("CaseyCustomerService@claimsense.com", "Casey", "customer_service"),
    ("AlexAuditor@claimsense.com", "Alex", "auditor"),
]


def passwords_file() -> Path:
    return Path(os.environ.get("CLAIMSENSE_PASSWORDS_FILE") or BASE_DIR / ".demo_passwords")


def load_passwords(path: Path) -> dict[str, str]:
    """Read "email password" lines, adding a random password for any user without one."""
    found = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2:
                found[parts[0]] = parts[1]
    if any(email not in found for email, _, _ in DEMO_USERS):
        for email, name, _ in DEMO_USERS:
            found.setdefault(email, f"{name.lower()}{1000 + secrets.randbelow(9000)}")
        path.touch(mode=0o600)
        path.write_text("".join(f"{email} {found[email]}\n" for email, _, _ in DEMO_USERS))
        path.chmod(0o600)
    return found


def seed(sessions, passwords: dict[str, str]) -> int:
    """Create missing users and replace any password that no longer matches. Returns the count."""
    changed = 0
    with sessions.begin() as session:
        for email, name, role in DEMO_USERS:
            user = session.get(UserRow, email.lower())
            if user is None:
                session.add(UserRow(email=email.lower(), name=name, role=role,
                                    password_hash=hash_password(passwords[email])))
            elif not matches(passwords[email], user.password_hash):
                user.password_hash = hash_password(passwords[email])
            else:
                continue
            changed += 1
    return changed


if __name__ == "__main__":
    path = passwords_file()
    count = seed(make_session_factory(load_settings().database_url), load_passwords(path))
    print(f"Set up {count} user(s). Passwords are in {path}")
