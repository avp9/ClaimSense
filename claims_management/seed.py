"""Load synthetic claims. Safe to run repeatedly: existing claims are left alone.

    python3 -m claims_management.seed
"""
from datetime import date, datetime, timezone

from .config import load_settings
from .db import (AdjusterDecisionRow, ClaimAccessRow, ClaimHistoryRow, ClaimRow,
                 make_session_factory)


def _at(year, month, day):
    return datetime(year, month, day, 9, 0, tzinfo=timezone.utc)


def _incident(day, time, loss_type, location, narrative, damage, injury=False, witnesses=0):
    return {"incident_date": day, "incident_time_local": time, "loss_type": loss_type,
            "location": location, "narrative": narrative, "damage_description": damage,
            "injury_reported": injury, "witnesses": witnesses}


CLAIMS = [
    ("CLM-2024-2822", date(2024, 2, 1), "open", _incident(
        "2024-01-31", "02:14", "collision", "Route 9",
        "Hit a pothole and the car hit a guardrail. No one else involved.",
        "tires, rim, control arm")),
    ("CLM-2024-3001", date(2024, 3, 5), "under_review", _incident(
        "2024-03-04", "14:30", "collision", "Main St and 4th Ave",
        "Rear-ended while stopped at a red light.", "rear bumper, tail light", witnesses=1)),
    ("CLM-2024-3002", date(2024, 4, 11), "decided", _incident(
        "2024-04-10", None, "glass", "Highway 17",
        "A stone cracked the windscreen.", "windscreen")),
]
POLICY_IDS = {"CLM-2024-2822": "POL-0007731", "CLM-2024-3001": "POL-0004102",
              "CLM-2024-3002": "POL-0005519"}
# claim -> (claimant token, repair estimate in cents or None if not yet received)
CLAIMANTS = {"CLM-2024-2822": ("CLMNT-A91F", 310_000), "CLM-2024-3001": ("CLMNT-B207", 180_000),
             "CLM-2024-3002": ("CLMNT-C550", None)}
# users -> claims they may see. adj-2 deliberately cannot see the first claim.
ACCESS = {
    "adj-1": ["CLM-2024-2822", "CLM-2024-3001"],
    "adj-2": ["CLM-2024-3002"],
    "agent-1": ["CLM-2024-2822", "CLM-2024-3001"],
}


def seed(sessions) -> int:
    added = 0
    with sessions.begin() as session:
        for claim_id, filed, status, incident in CLAIMS:
            policy_id = POLICY_IDS[claim_id]
            claimant, repair = CLAIMANTS[claim_id]
            if session.get(ClaimRow, claim_id):
                continue
            session.add(ClaimRow(claim_id=claim_id, policy_id=policy_id, claimant_token=claimant,
                                 repair_estimate_minor=repair, claim_date=filed,
                                 claim_status=status, incident_details=incident))
            session.flush()
            session.add(ClaimHistoryRow(
                claim_id=claim_id, actor="system", event="Claim filed",
                occurred_at=_at(filed.year, filed.month, filed.day)))
            added += 1
        if added and not session.query(AdjusterDecisionRow).first():
            session.add(AdjusterDecisionRow(
                claim_id="CLM-2024-3002", adjuster_id="adj-2", outcome="approve",
                reasoning="Glass damage covered under comprehensive.",
                decided_at=_at(2024, 4, 12)))
        for user_id, claim_ids in ACCESS.items():
            for claim_id in claim_ids:
                if not session.get(ClaimAccessRow, (user_id, claim_id)):
                    session.add(ClaimAccessRow(user_id=user_id, claim_id=claim_id))
    return added


if __name__ == "__main__":
    from . import demo

    sessions = make_session_factory(load_settings().database_url)
    print(f"Seeded {seed(sessions) + demo.seed(sessions)} new claim(s).")
