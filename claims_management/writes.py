"""Writes by people: register a claim, record a decision or payment, set a fraud flag (D-027).

Only the gateway may call these. Each write, its history entry and its idempotency key commit in
one transaction. No money moves: a payment is a record.
"""
import hashlib
import json
import uuid
from datetime import date
from typing import Literal

from fastapi import Depends, FastAPI, Header, Request, Response
from pydantic import Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from . import schemas
from .auth import ApiError, Principal, audit, current_principal, forbid, require_claim_access
from .db import (AdjusterDecisionRow, ClaimAccessRow, ClaimantRow, ClaimHistoryRow, ClaimRow,
                 FraudFlagRow, IdempotencyRow, PaymentRow, utcnow)

WRITE_ATTEMPTS = 20
Users = list[str]


class Claimant(schemas.Strict):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=120, pattern=r"^[^@\s]+@[^@\s]+$")
    phone: str = Field(min_length=3, max_length=30)
    address: str = Field(min_length=3, max_length=200)


class NewClaim(schemas.Strict):
    policy_id: str = Field(pattern=r"^POL-\d{7}$")
    policy_holder_token: str | None = Field(None, max_length=20)  # filled in by the gateway
    claimant: Claimant
    incident: schemas.IncidentDetails
    repair_estimate_minor: int | None = Field(None, ge=0, le=100_000_000)
    assignees: Users = Field(max_length=50)


class NewDecision(schemas.Strict):
    outcome: schemas.DecisionOutcome
    reasoning: str = Field(min_length=5, max_length=2000)
    investigators: Users = Field(default=[], max_length=50)  # who gets a referred claim


class NewPayment(schemas.Strict):
    amount_minor: int = Field(gt=0)
    status: Literal["pending", "paid"]
    ceiling_minor: int = Field(ge=0)  # the most this claim may be paid, worked out by the gateway


class FlagChange(schemas.Strict):
    action: Literal["raise", "clear"]
    reason: str = Field(min_length=5, max_length=1000)


def _conflict(message: str) -> ApiError:
    return ApiError(409, "conflict", message)


def _open_flags(session, claim_id: str):
    return session.scalars(select(FraudFlagRow).where(
        FraudFlagRow.claim_id == claim_id, FraudFlagRow.status == "open")).all()


def _history(session, claim_id: str, actor: str, event: str) -> None:
    session.add(ClaimHistoryRow(claim_id=claim_id, occurred_at=utcnow(), actor=actor, event=event))


def _grant(session, users: Users, claim_id: str) -> None:
    for user in dict.fromkeys(users):
        if not session.get(ClaimAccessRow, (user, claim_id)):
            session.add(ClaimAccessRow(user_id=user, claim_id=claim_id))


def add_write_routes(app: FastAPI) -> None:
    def require(request: Request, principal: Principal, role: str, claim_id: str | None = None):
        if request.state.caller != "gateway" or principal.role != role:
            forbid(request, principal)
        if claim_id is not None:
            require_claim_access(request, principal, claim_id)

    def once(request: Request, response: Response, principal: Principal, key: str,
             payload: dict, work):
        """Run `work(session)` at most once for this user and Idempotency-Key."""
        digest = hashlib.sha256(json.dumps([request.url.path, payload], sort_keys=True,
                                           separators=(",", ":")).encode()).hexdigest()
        for _ in range(WRITE_ATTEMPTS):  # a unique constraint fails if another write got in first
            try:
                with request.app.state.sessions.begin() as session:
                    seen = session.get(IdempotencyRow, (principal.user_id, key))
                    if seen is None:
                        result = work(session)
                        session.add(IdempotencyRow(user_id=principal.user_id, key=key,
                                                   request_hash=digest, response=result))
                        outcome = "written"
                    elif seen.request_hash == digest:
                        result, outcome = seen.response, "replayed"
                    else:
                        raise ApiError(409, "idempotency_conflict",
                                       "This Idempotency-Key was already used for a different request.")
                break
            except IntegrityError:
                continue
            except ApiError as error:
                audit(request, principal.user_id, principal.role, error.code)
                raise
        else:
            raise ApiError(503, "upstream_unavailable", "Busy, retry with the same key.", True)
        audit(request, principal.user_id, principal.role, outcome)
        if outcome == "replayed":
            response.headers["Idempotent-Replayed"] = "true"
        return result

    Key = Header(min_length=8, max_length=128)

    @app.post("/claims")
    def register(body: NewClaim, request: Request, response: Response,
                 idempotency_key: str = Key, principal: Principal = Depends(current_principal)):
        require(request, principal, "intake")
        today = date.today()
        if body.incident.incident_date > today:
            raise ApiError(422, "validation_error", "The incident date is in the future.")

        def work(session):
            prefix = f"CLM-{today.year}-"
            last = session.scalar(select(func.max(ClaimRow.claim_id))
                                  .where(ClaimRow.claim_id.startswith(prefix)))
            claim_id = f"{prefix}{int(last[-4:]) + 1 if last else 1:04d}"
            # An existing policyholder keeps their token, so driver checks still work.
            holder = body.policy_holder_token and session.get(ClaimantRow, body.policy_holder_token)
            if holder and holder.name.casefold() == body.claimant.name.strip().casefold():
                token = holder.claimant_token
            else:
                token = f"CLMNT-{uuid.uuid4().hex[:8].upper()}"
                session.add(ClaimantRow(claimant_token=token, **body.claimant.model_dump()))
            session.add(ClaimRow(
                claim_id=claim_id, policy_id=body.policy_id, claimant_token=token,
                repair_estimate_minor=body.repair_estimate_minor, claim_date=today,
                claim_status="open", incident_details=body.incident.model_dump(mode="json")))
            session.flush()
            _history(session, claim_id, principal.user_id, "Claim filed")
            _grant(session, [principal.user_id, *body.assignees], claim_id)
            return {"claim_id": claim_id}

        return once(request, response, principal, idempotency_key, body.model_dump(mode="json"), work)

    @app.post("/claims/{claim_id}/decisions")
    def decide(claim_id: str, body: NewDecision, request: Request, response: Response,
               idempotency_key: str = Key, principal: Principal = Depends(current_principal)):
        require(request, principal, "adjuster", claim_id)

        def work(session):
            final = body.outcome.value in ("approve", "deny")
            if body.outcome.value == "approve" and _open_flags(session, claim_id):
                raise _conflict("This claim is under special review and cannot be approved yet.")
            # The condition is part of the update, so two decisions cannot both get through.
            changed = session.execute(update(ClaimRow).where(
                ClaimRow.claim_id == claim_id, ClaimRow.claim_status.not_in(["decided", "closed"]))
                .values(claim_status="decided" if final else "under_review")).rowcount
            if not changed:
                raise _conflict("This claim has already been decided or closed.")
            session.add(AdjusterDecisionRow(
                claim_id=claim_id, adjuster_id=principal.user_id, outcome=body.outcome.value,
                reasoning=body.reasoning, decided_at=utcnow()))
            _history(session, claim_id, principal.user_id, f"Adjuster decision: {body.outcome.value}")
            if body.outcome.value == "route":
                _grant(session, body.investigators, claim_id)
                if not _open_flags(session, claim_id):
                    session.add(FraudFlagRow(
                        claim_id=claim_id, status="open", raised_by=principal.user_id,
                        raised_at=utcnow(), reason=f"Referred by the adjuster: {body.reasoning}"[:1000]))
            return {"claim_id": claim_id, "outcome": body.outcome.value}

        return once(request, response, principal, idempotency_key, body.model_dump(mode="json"), work)

    @app.post("/claims/{claim_id}/payments")
    def pay(claim_id: str, body: NewPayment, request: Request, response: Response,
            idempotency_key: str = Key, principal: Principal = Depends(current_principal)):
        require(request, principal, "adjuster", claim_id)

        def work(session):
            latest = session.scalars(select(AdjusterDecisionRow)
                                     .where(AdjusterDecisionRow.claim_id == claim_id)
                                     .order_by(AdjusterDecisionRow.id.desc()).limit(1)).first()
            if latest is None or latest.outcome != "approve":
                raise _conflict("Payments can be recorded only on an approved claim.")
            if _open_flags(session, claim_id):
                raise _conflict("This claim is under special review, so payments are on hold.")
            amounts = session.scalars(select(PaymentRow.amount_minor)
                                      .where(PaymentRow.claim_id == claim_id)).all()
            left = body.ceiling_minor - sum(amounts)
            if body.amount_minor > left:
                raise _conflict(f"Only ${max(left, 0) / 100:,.2f} is left to pay on this claim.")
            payment_id = f"PAY-{claim_id[4:]}-{len(amounts) + 1:02d}"
            session.add(PaymentRow(payment_id=payment_id, claim_id=claim_id, status=body.status,
                                   amount_minor=body.amount_minor,
                                   paid_on=date.today() if body.status == "paid" else None))
            _history(session, claim_id, principal.user_id, "Payment recorded")
            return {"claim_id": claim_id, "payment_id": payment_id}

        payload = body.model_dump(mode="json", exclude={"ceiling_minor"})
        return once(request, response, principal, idempotency_key, payload, work)

    @app.post("/claims/{claim_id}/fraud-flags")
    def flag(claim_id: str, body: FlagChange, request: Request, response: Response,
             idempotency_key: str = Key, principal: Principal = Depends(current_principal)):
        require(request, principal, "fraud_investigator", claim_id)

        def work(session):
            open_flags = _open_flags(session, claim_id)
            if body.action == "raise":
                if open_flags:
                    raise _conflict("This claim already has an open fraud flag.")
                session.add(FraudFlagRow(claim_id=claim_id, status="open", reason=body.reason,
                                         raised_by=principal.user_id, raised_at=utcnow()))
            else:
                if not open_flags:
                    raise _conflict("There is no open fraud flag to clear.")
                for row in open_flags:
                    row.status = "cleared"
                    row.reason = f"{row.reason} | Cleared: {body.reason}"
            # Deliberately vague: history is shown to roles that may not see fraud flags.
            _history(session, claim_id, principal.user_id, "Claim record updated")
            return {"claim_id": claim_id, "action": body.action}

        return once(request, response, principal, idempotency_key, body.model_dump(mode="json"), work)
