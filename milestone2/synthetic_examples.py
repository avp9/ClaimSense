"""Synthetic data examples (claim, policy, documents) validated against contracts.py.

Run:  python3 synthetic_examples.py   (from this folder)
Prints the JSON used in 06-synthetic-data-shapes.md and fails if any example
does not satisfy the typed contracts.
"""
import json
from datetime import date, datetime, timezone

from contracts import Citation, Claim, CoPilotRecommendation, Document, DocumentRef, Money, Policy

claim = Claim(
    claim_id="CLM-2024-2822",
    policy_id="POL-0007731",
    claimant_name_token="CLMNT-A91F",
    incident_date=date(2024, 1, 31),
    incident_time_local="02:14",
    notice_date=date(2024, 2, 1),
    loss_type="collision",
    narrative="Hit a pothole on Route 9 and the car hit a guardrail. No one else involved.",
    damage_description="pothole; tires, rim, control arm",
    repair_estimate=Money(amount_minor=310000),
    vehicle_value=Money(amount_minor=1050000),
    injury_reported=False,
    witnesses=0,
    status="open",
    prior_claim_ids=(),
    document_ids=("DOC-2822-01", "DOC-2822-02"),
)

policy = Policy(
    policy_id="POL-0007731",
    status_field="Active",              # stale: the term ended 28 Jan 2024
    term_start=date(2023, 1, 28),
    term_end=date(2024, 1, 28),
    cancelled_on=None,
    listed_driver_tokens=("CLMNT-A91F",),
    vehicle_value=Money(amount_minor=1050000),
    deductible=Money(amount_minor=50000),
    coverage_limit=Money(amount_minor=2500000),
    coverages=("collision", "comprehensive"),
    clause_ids=("CLS-COL-001", "CLS-PER-006", "CLS-EXC-014"),
)

documents = [
    Document(
        ref=DocumentRef(
            document_id="DOC-2822-01",
            kind="repair_estimate",
            uploaded_at=datetime(2024, 2, 2, 10, 0, tzinfo=timezone.utc),
            mime_type="application/pdf",
            size_bytes=48211,
        ),
        text="Estimate: tires, rim, control arm. Total $3,100.00. Date 2024-02-01.",
        document_date=date(2024, 2, 1),
        sha256="0" * 64,
    ),
    Document(
        ref=DocumentRef(
            document_id="DOC-2822-02",
            kind="medical_note",
            uploaded_at=datetime(2024, 2, 3, 9, 30, tzinfo=timezone.utc),
            mime_type="text/plain",
            size_bytes=612,
        ),
        text="Patient reports neck pain beginning before 31 Jan. No acute findings.",
        document_date=date(2024, 2, 2),
        sha256="1" * 64,
    ),
]

# Model output for the stale-status case: produced by the model (gpt-4o-mini), traced in LangSmith.
recommendation = CoPilotRecommendation(
    claim_id="CLM-2024-2822",
    outcome="deny",
    reasoning=(
        "The loss on 2024-01-31 falls after the policy term ended on 2024-01-28, "
        "although the status field still reads Active."
    ),
    citations=(
        Citation(kind="clause", ref_id="CLS-PER-006"),
        Citation(kind="claim_field", ref_id="incident_date"),
    ),
    produced_by="model",
    confidence="high",
    model_name="gpt-4o-mini",
    trace_id="synthetic-trace-0001",
)

# Same case when the model call fails: code produces the verdict and no model is named.
fallback_recommendation = CoPilotRecommendation(
    claim_id="CLM-2024-2822",
    outcome="deny",
    reasoning="Deterministic fallback: loss date is outside the policy term.",
    citations=(Citation(kind="claim_field", ref_id="incident_date"),),
    produced_by="deterministic_fallback",
    confidence="medium",
)

if __name__ == "__main__":
    for name, obj in [("claim", claim), ("policy", policy)] + [
        (d.ref.document_id, d) for d in documents
    ] + [
        ("recommendation (model)", recommendation),
        ("recommendation (fallback)", fallback_recommendation),
    ]:
        print(f"--- {name}")
        print(json.dumps(json.loads(obj.model_dump_json()), indent=2))
    # deterministic check the architecture assigns to code
    in_term = policy.term_start <= claim.incident_date <= policy.term_end
    print(f"\nin_term (computed by code): {in_term}  | status_field says: {policy.status_field}")
