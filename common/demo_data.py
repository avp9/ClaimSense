"""Invented claims for the screens. Each service loads its own part when run as a seed script.

Names, addresses and phone numbers are fictional.
"""
from datetime import date, datetime, timedelta, timezone

ALICE, IVAN = "aliceadjuster@claimsense.com", "ivanintakeuser@claimsense.com"
FRANK, CASEY = "frankfraudinvestigator@claimsense.com", "caseycustomerservice@claimsense.com"
P, E, M, PHOTO = "police_report", "repair_estimate", "medical_note", "photo"

# number, claimant, loss type, status, decision, narrative, damage, estimate cents,
# documents (kind, text), assigned to, payment (cents, status), fraud flag, injury
_ROWS = [
    (1, "Dana Whitlock", "collision", "open", None, "Another car reversed into my parked car.",
     "front bumper", 120_000, [(P, "Low speed collision in a car park."), (PHOTO, None),
     (E, "Front bumper. $1,200.")], (IVAN, ALICE, CASEY), None, None, False),
    (2, "Marcus Oyelaran", "glass", "open", None, "A stone cracked my windscreen on the motorway.",
     "windscreen", 62_000, [(PHOTO, None)], (IVAN, ALICE, CASEY), None, None, False),
    (3, "Priya Natarajan", "weather", "under_review", None, "Hail dented the bonnet and roof.",
     "bonnet and roof", 340_000, [(PHOTO, None), (E, "Bonnet and roof dents. $3,400.")],
     (ALICE, CASEY), None, None, False),
    (4, "Tom Becker", "collision", "under_review", None,
     "A car came from the left at a roundabout and hit my door.", "driver door", 220_000,
     [(P, "Damage consistent with striking a post. No other vehicle involved."), (PHOTO, None),
      (E, "Driver door and wing. $2,200.")], (ALICE, FRANK, CASEY),
     None, "Police report says no other vehicle was involved.", False),
    (5, "Elena Marsh", "theft", "under_review", None, "My car was taken from outside work.",
     "vehicle missing", None, [], (ALICE, FRANK), None, None, False),
    (6, "Sam Okafor", "comprehensive", "decided", "approve", "A deer ran into the side of the car.",
     "side panels", 185_000, [(PHOTO, None), (E, "Side panels. $1,850.")],
     (ALICE, CASEY), (135_000, "paid"), None, False),
    (7, "Grace Lindqvist", "collision", "decided", "deny", "I clipped a bollard after the policy ended.",
     "rear quarter", 90_000, [(P, "Single vehicle contact with a bollard."), (PHOTO, None),
     (E, "Rear quarter panel. $900.")], (ALICE, CASEY), None, None, False),
    (8, "Noah Fairbanks", "glass", "decided", "approve", "Side window smashed overnight.",
     "side window", 41_000, [(PHOTO, None), (E, "Side window. $410.")],
     (ALICE, CASEY), (0, "pending"), None, False),
    (9, "Iris Delgado", "collision", "open", None, "I was rear-ended and my neck hurts.",
     "rear bumper", 150_000, [(P, "Rear-end collision in traffic."), (PHOTO, None),
     (E, "Rear bumper. $1,500.")], (IVAN, ALICE, CASEY), None, None, True),
    (10, "Victor Hale", "other", "under_review", None,
     "The same wing mirror has been broken again, the fifth time this year.", "wing mirror", 39_000,
     [(PHOTO, None), (E, "Nearside mirror. $390.")], (FRANK, ALICE),
     None, "Repeated claims for the same damage.", False),
    (11, "Hannah Kuro", "comprehensive", "closed", "approve", "Vandals scratched the paintwork.",
     "paintwork", 76_000, [(PHOTO, None), (E, "Respray two panels. $760.")],
     (CASEY, FRANK), (26_000, "paid"), None, False),
    (12, "Owen Pratt", "collision", "open", None, "I slid on ice into a wall.", "front end", 480_000,
     [(PHOTO, None)], (IVAN, CASEY), None, None, False),
]


def claim_id(number: int) -> str:
    return f"CLM-2025-{1000 + number}"


def claims() -> list[dict]:
    result = []
    for (number, name, loss, status, decision, narrative, damage, estimate, documents,
         users, payment, flag, injury) in _ROWS:
        incident = date(2025, 10, 1) + timedelta(days=number * 4)
        first, last = name.lower().split(" ")
        result.append({
            "claim_id": claim_id(number), "number": number, "policy_id": f"POL-90000{number:02d}",
            "token": f"CLMNT-D{number:03d}", "incident_date": incident,
            "filed": incident + timedelta(days=1), "status": status, "decision": decision,
            "documents": documents, "users": users, "payment": payment, "fraud": flag,
            "estimate": estimate, "loss_type": loss,
            "claimant": {"name": name, "email": f"{first}.{last}@example.com",
                         "phone": f"+1 555 01{number:02d}", "address": f"{number * 7} Sample Street"},
            "incident": {"incident_date": incident.isoformat(), "incident_time_local": "09:30",
                         "loss_type": loss, "location": "Not recorded", "narrative": narrative,
                         "damage_description": damage, "injury_reported": injury, "witnesses": 0},
        })
    return result


def at(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 10, 0, tzinfo=timezone.utc)
