"""Create the demo sign-ins. Safe to run repeatedly.

    python3 -m gateway.seed

These passwords are for a local demo with invented data. This file is public: never deploy them.
"""
from .config import load_settings
from .db import UserRow, make_session_factory
from .passwords import hash_password

# (email, name, role, demo password)
DEMO_USERS = [
    ("IvanIntakeUser@claimsense.com", "Ivan", "intake", "ivan-intake-1"),
    ("AliceAdjuster@claimsense.com", "Alice", "adjuster", "alice-adjust-1"),
    ("FrankFraudInvestigator@claimsense.com", "Frank", "fraud_investigator", "frank-fraud-1"),
    ("CaseyCustomerService@claimsense.com", "Casey", "customer_service", "casey-service-1"),
    ("AlexAuditor@claimsense.com", "Alex", "auditor", "alex-audit-1"),
]


def seed(sessions) -> int:
    added = 0
    with sessions.begin() as session:
        for email, name, role, password in DEMO_USERS:
            if not session.get(UserRow, email.lower()):
                session.add(UserRow(email=email.lower(), name=name, role=role,
                                    password_hash=hash_password(password)))
                added += 1
    return added


if __name__ == "__main__":
    print(f"Seeded {seed(make_session_factory(load_settings().database_url))} new user(s).")
