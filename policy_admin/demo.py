"""Invented policies for the demo claims."""
from datetime import date

from common import demo_data

from .db import PolicyRow
from .seed import _ids, _policy


def seed(sessions) -> int:
    added = 0
    with sessions.begin() as session:
        for c in demo_data.claims():
            if session.get(PolicyRow, c["policy_id"]):
                continue
            # Claim 7 is the one filed after its policy ended.
            end = date(2025, 10, 20) if c["number"] == 7 else date(2026, 12, 31)
            session.add(PolicyRow(**_policy(
                c["policy_id"], "Active", date(2025, 1, 1), end, c["token"], 2_000_000,
                ["collision", "comprehensive"],
                _ids("PER", "COL", "CMP", "EXC", "DRV", "USE", "FRD"))))
            added += 1
    return added
