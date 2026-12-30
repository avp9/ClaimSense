"""FastAPI application and routes."""
import hashlib
import json

from fastapi import Depends, FastAPI, Header, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from common.web import base_app, error_response

from . import schemas
from .auth import (ApiError, Principal, audit, current_principal, forbid,
                   require_claim_access)
from .config import Settings, load_settings
from .writes import add_write_routes
from .db import (AdjusterDecisionRow, AgentRecommendationRow, AuditRow, ClaimAccessRow,
                 ClaimantRow, ClaimHistoryRow, ClaimRow, FraudFlagRow, IdempotencyRow,
                 PaymentRow, make_session_factory, utcnow)

WRITE_ATTEMPTS = 20


def _claim_view(session, row: ClaimRow) -> schemas.Claim:
    history = session.scalars(select(ClaimHistoryRow)
                              .where(ClaimHistoryRow.claim_id == row.claim_id)
                              .order_by(ClaimHistoryRow.id)).all()
    decisions = session.scalars(select(AdjusterDecisionRow)
                                .where(AdjusterDecisionRow.claim_id == row.claim_id)
                                .order_by(AdjusterDecisionRow.id)).all()
    latest = session.scalars(select(AgentRecommendationRow)
                             .where(AgentRecommendationRow.claim_id == row.claim_id)
                             .order_by(AgentRecommendationRow.version.desc()).limit(1)).first()
    fields = lambda obj, model: {name: getattr(obj, name) for name in model.model_fields}
    return schemas.Claim(
        ClaimID=row.claim_id,
        PolicyID=row.policy_id,
        ClaimantToken=row.claimant_token,
        RepairEstimate=(None if row.repair_estimate_minor is None
                        else schemas.Money(amount_minor=row.repair_estimate_minor)),
        ClaimDate=row.claim_date,
        IncidentDetails=row.incident_details,
        ClaimStatus=row.claim_status,
        ClaimHistory=[fields(h, schemas.HistoryEntry) for h in history],
        AdjusterDecisions=[fields(d, schemas.AdjusterDecision) for d in decisions],
        AgentRecommendedDecision=fields(latest, schemas.AgentRecommendation) if latest else None,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = base_app("ClaimsManagement", settings.service_keys)
    app.state.jwt_secret = settings.jwt_secret
    app.state.sessions = make_session_factory(settings.database_url)
    app.state.audit_model = AuditRow

    add_write_routes(app)

    @app.get("/ops/confirmations")
    def confirmations(request: Request, principal: Principal = Depends(current_principal)):
        """Counts only: how often the adjuster agreed with the draft in front of them."""
        if request.state.caller != "gateway" or principal.role != "auditor":
            forbid(request, principal)
        counts = {"confirmed": 0, "overridden": 0, "no_recommendation": 0}
        with request.app.state.sessions() as session:
            for decision in session.scalars(select(AdjusterDecisionRow)).all():
                seen = session.scalar(
                    select(AgentRecommendationRow.outcome)
                    .where(AgentRecommendationRow.claim_id == decision.claim_id,
                           AgentRecommendationRow.created_at <= decision.decided_at)
                    .order_by(AgentRecommendationRow.version.desc()).limit(1))
                key = ("no_recommendation" if seen is None
                       else "confirmed" if seen == decision.outcome else "overridden")
                counts[key] += 1
        audit(request, principal.user_id, principal.role, "ok")
        return counts

    @app.get("/claims", response_model=schemas.ClaimList)
    def list_claims(request: Request, principal: Principal = Depends(current_principal),
                    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        query = select(ClaimRow)
        if principal.role != "auditor":
            query = query.join(ClaimAccessRow, ClaimAccessRow.claim_id == ClaimRow.claim_id) \
                         .where(ClaimAccessRow.user_id == principal.user_id)
        with request.app.state.sessions() as session:
            total = session.scalar(select(func.count()).select_from(query.subquery()))
            rows = session.scalars(query.order_by(ClaimRow.claim_id)
                                   .limit(limit).offset(offset)).all()
        audit(request, principal.user_id, principal.role, "ok")
        return schemas.ClaimList(total=total, limit=limit, offset=offset, items=[
            schemas.ClaimSummary(ClaimID=r.claim_id, ClaimDate=r.claim_date,
                                 ClaimStatus=r.claim_status) for r in rows])

    @app.get("/claims/{claim_id}", response_model=schemas.Claim)
    def get_claim(claim_id: str, request: Request,
                  principal: Principal = Depends(current_principal)):
        require_claim_access(request, principal, claim_id)
        with request.app.state.sessions() as session:
            row = session.get(ClaimRow, claim_id)
            view = _claim_view(session, row) if row else None
        audit(request, principal.user_id, principal.role, "ok" if view else "not_found")
        if view is None:
            raise ApiError(404, "not_found", "Claim not found.")
        return view

    @app.get("/claims/{claim_id}/records")
    def get_records(claim_id: str, request: Request,
                    principal: Principal = Depends(current_principal)):
        """Personal data, payments and fraud flags. The gateway filters them by role."""
        if request.state.caller != "gateway":
            forbid(request, principal)
        require_claim_access(request, principal, claim_id)
        with request.app.state.sessions() as session:
            row = session.get(ClaimRow, claim_id)
            if row is not None:
                person = session.get(ClaimantRow, row.claimant_token)
                payments = session.scalars(select(PaymentRow).where(PaymentRow.claim_id == claim_id)
                                           .order_by(PaymentRow.payment_id)).all()
                flags = session.scalars(select(FraudFlagRow).where(FraudFlagRow.claim_id == claim_id)
                                        .order_by(FraudFlagRow.id)).all()
        audit(request, principal.user_id, principal.role, "ok" if row else "not_found")
        if row is None:
            raise ApiError(404, "not_found", "Claim not found.")
        return {
            "claimant": person and {"name": person.name, "email": person.email,
                                    "phone": person.phone, "address": person.address},
            "payments": [{"payment_id": p.payment_id, "amount_minor": p.amount_minor,
                          "status": p.status, "paid_on": p.paid_on} for p in payments],
            "fraud_flags": [{"status": f.status, "reason": f.reason, "raised_by": f.raised_by,
                             "raised_at": f.raised_at} for f in flags],
        }

    @app.put("/claims/{claim_id}/agent-recommendation",
             response_model=schemas.AgentRecommendation)
    def put_recommendation(
        claim_id: str, body: schemas.AgentRecommendationIn, request: Request, response: Response,
        idempotency_key: str = Header(min_length=8, max_length=128),
        principal: Principal = Depends(current_principal),
    ):
        """Idempotent write. Never changes ClaimStatus or AdjusterDecisions."""
        if request.state.caller != "gateway" or principal.role != "agent_service":
            forbid(request, principal)
        require_claim_access(request, principal, claim_id)
        canonical = json.dumps({"claim_id": claim_id, "body": body.model_dump(mode="json")},
                               sort_keys=True, separators=(",", ":"))
        request_hash = hashlib.sha256(canonical.encode()).hexdigest()

        # The recommendation, history entry and key are committed together. If a concurrent
        # request wins the race, a unique constraint fails here and we look again.
        for _ in range(WRITE_ATTEMPTS):
            try:
                with request.app.state.sessions.begin() as session:
                    seen = session.get(IdempotencyRow, (principal.user_id, idempotency_key))
                    if seen is not None:
                        if seen.request_hash != request_hash:
                            result, stored = "idempotency_conflict", None
                        else:
                            result, stored = "replayed", seen.response
                    else:
                        previous = session.scalar(
                            select(func.max(AgentRecommendationRow.version))
                            .where(AgentRecommendationRow.claim_id == claim_id))
                        now = utcnow()
                        saved = schemas.AgentRecommendation(
                            **body.model_dump(), version=(previous or 0) + 1,
                            written_by=principal.user_id, created_at=now)
                        stored = saved.model_dump(mode="json")
                        session.add(AgentRecommendationRow(
                            claim_id=claim_id, version=saved.version,
                            outcome=saved.outcome.value, reasoning=saved.reasoning,
                            citations=stored["citations"], produced_by=saved.produced_by,
                            confidence=saved.confidence, written_by=saved.written_by,
                            model_name=saved.model_name, trace_id=saved.trace_id,
                            created_at=now))
                        session.add(ClaimHistoryRow(
                            claim_id=claim_id, occurred_at=now, actor=principal.user_id,
                            event=f"Agent recommendation v{saved.version}: {saved.outcome.value}"))
                        session.add(IdempotencyRow(
                            user_id=principal.user_id, key=idempotency_key,
                            request_hash=request_hash, response=stored))
                        result = "written"
                break
            except IntegrityError:
                continue
        else:
            audit(request, principal.user_id, principal.role, "write_contention")
            return error_response(request, 503, "upstream_unavailable", "Busy, retry with the same key.",
                          retryable=True)

        audit(request, principal.user_id, principal.role, result)
        if result == "idempotency_conflict":
            raise ApiError(409, "idempotency_conflict",
                           "This Idempotency-Key was already used for a different request.")
        if result == "replayed":
            response.headers["Idempotent-Replayed"] = "true"
        return stored

    return app
