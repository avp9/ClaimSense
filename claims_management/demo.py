"""Invented claims, claimants, payments and fraud flags for the screens."""
from common import demo_data

from .db import (AdjusterDecisionRow, ClaimAccessRow, ClaimantRow, ClaimHistoryRow, ClaimRow,
                 FraudFlagRow, PaymentRow)


def seed(sessions) -> int:
    added = 0
    with sessions.begin() as session:
        for c in demo_data.claims():
            if session.get(ClaimRow, c["claim_id"]):
                continue
            session.add(ClaimRow(
                claim_id=c["claim_id"], policy_id=c["policy_id"], claimant_token=c["token"],
                repair_estimate_minor=c["estimate"], claim_date=c["filed"],
                claim_status=c["status"], incident_details=c["incident"]))
            session.add(ClaimantRow(claimant_token=c["token"], **c["claimant"]))
            session.flush()
            session.add(ClaimHistoryRow(claim_id=c["claim_id"], actor="system",
                                        event="Claim filed", occurred_at=demo_data.at(c["filed"])))
            if c["decision"]:
                session.add(AdjusterDecisionRow(
                    claim_id=c["claim_id"], adjuster_id=demo_data.ALICE, outcome=c["decision"],
                    reasoning="Demo decision.", decided_at=demo_data.at(c["filed"])))
            if c["payment"]:
                amount, status = c["payment"]
                session.add(PaymentRow(
                    payment_id=f"PAY-{c['number']:04d}", claim_id=c["claim_id"], status=status,
                    amount_minor=amount or c["estimate"],
                    paid_on=c["filed"] if status == "paid" else None))
            if c["fraud"]:
                session.add(FraudFlagRow(claim_id=c["claim_id"], status="open", reason=c["fraud"],
                                         raised_by=demo_data.FRANK, raised_at=demo_data.at(c["filed"])))
            for user in (*c["users"], "agent-1"):  # agent-1 lets the AI pipeline review the claim
                session.add(ClaimAccessRow(user_id=user, claim_id=c["claim_id"]))
            added += 1
    return added
