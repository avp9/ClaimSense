"""FastAPI application and routes. Read only."""
from datetime import date

import httpx
from fastapi import Depends, FastAPI, Path, Query, Request
from sqlalchemy import select

from common.auth import ApiError, Principal, audit, current_principal, forbid
from common.guard import ask_claims, claims_http_client
from common.web import base_app

from . import schemas
from .config import Settings, load_settings
from .db import AuditRow, ClauseRow, PolicyRow, make_session_factory
from .rules import not_in_force_reason
from .search import search

ClaimId = Path(pattern=r"^CLM-\d{4}-\d{4}$")
ClauseId = Path(pattern=r"^CLS-[A-Z]{3}-\d{3}$")


def _policy(row: PolicyRow) -> schemas.Policy:
    money = lambda minor: schemas.Money(amount_minor=minor)
    return schemas.Policy(
        policy_id=row.policy_id, status_field=row.status_field, term_start=row.term_start,
        term_end=row.term_end, cancelled_on=row.cancelled_on,
        listed_driver_tokens=row.listed_driver_tokens,
        vehicle_value=money(row.vehicle_value_minor), deductible=money(row.deductible_minor),
        coverage_limit=money(row.coverage_limit_minor), coverages=row.coverages,
        clause_ids=row.clause_ids)


def create_app(settings: Settings | None = None,
               claims_client: httpx.Client | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = base_app("PolicyAdministration", {"gateway": settings.gateway_key})
    app.state.jwt_secret = settings.jwt_secret
    app.state.sessions = make_session_factory(settings.database_url)
    app.state.audit_model = AuditRow
    app.state.claims = claims_client or claims_http_client(settings.claims_url, settings.own_key)

    def not_found(request: Request, principal: Principal, message: str):
        audit(request, principal.user_id, principal.role, "not_found")
        raise ApiError(404, "not_found", message)

    def guarded_policy(request: Request, principal: Principal, claim_id: str):
        """Access check first; the policy ID comes from the claim, never from the caller."""
        claim = ask_claims(request, principal, f"/claims/{claim_id}")
        with app.state.sessions() as session:
            row = session.get(PolicyRow, claim["PolicyID"])
        if row is None:
            not_found(request, principal, "Policy not found.")
        return claim, row

    def clauses_of(row: PolicyRow) -> list[ClauseRow]:
        with app.state.sessions() as session:
            return list(session.scalars(select(ClauseRow)
                                        .where(ClauseRow.clause_id.in_(row.clause_ids))
                                        .order_by(ClauseRow.clause_id)))

    @app.get("/policies/{policy_id}/holder")
    def policy_holder(request: Request, policy_id: str = Path(pattern=r"^POL-\d{7}$"),
                      principal: Principal = Depends(current_principal)):
        """For registering a claim: does the policy exist, and whose is it? No policy wording."""
        if principal.role != "intake":
            forbid(request, principal)
        with app.state.sessions() as session:
            row = session.get(PolicyRow, policy_id)
        if row is None:
            not_found(request, principal, "No policy with that number.")
        audit(request, principal.user_id, principal.role, "ok")
        return {"holder_token": row.listed_driver_tokens[0] if row.listed_driver_tokens else None}

    @app.get("/claims/{claim_id}/policy", response_model=schemas.PolicyForClaim)
    def get_policy(request: Request, claim_id: str = ClaimId,
                   principal: Principal = Depends(current_principal)):
        claim, row = guarded_policy(request, principal, claim_id)
        incident = date.fromisoformat(claim["IncidentDetails"]["incident_date"])
        reason = not_in_force_reason(incident, row.term_start, row.term_end, row.cancelled_on)
        audit(request, principal.user_id, principal.role, "ok")
        return schemas.PolicyForClaim(
            claim_id=claim_id, policy=_policy(row), incident_date=incident,
            in_force_on_incident_date=reason is None, not_in_force_reason=reason)

    @app.get("/claims/{claim_id}/policy/clauses", response_model=schemas.ClauseSearch)
    def search_clauses(request: Request, claim_id: str = ClaimId,
                       query: str = Query(min_length=2, max_length=500),
                       top_k: int = Query(5, ge=1, le=10),
                       principal: Principal = Depends(current_principal)):
        _, row = guarded_policy(request, principal, claim_id)
        hits = [schemas.ClauseHit(clause_id=c.clause_id, heading=c.heading, text=c.text,
                                  score=score)
                for c, score in search(query, clauses_of(row), top_k)]
        audit(request, principal.user_id, principal.role, "ok")
        return schemas.ClauseSearch(
            claim_id=claim_id, policy_id=row.policy_id, hits=hits,
            retrieved_clause_ids=[h.clause_id for h in hits])

    @app.get("/claims/{claim_id}/policy/clauses/{clause_id}", response_model=schemas.Clause)
    def get_clause(request: Request, claim_id: str = ClaimId, clause_id: str = ClauseId,
                   principal: Principal = Depends(current_principal)):
        _, row = guarded_policy(request, principal, claim_id)
        clause = next((c for c in clauses_of(row) if c.clause_id == clause_id), None)
        if clause is None:  # includes clauses that belong only to other policies
            not_found(request, principal, "Clause not found on this policy.")
        audit(request, principal.user_id, principal.role, "ok")
        return schemas.Clause(clause_id=clause.clause_id, heading=clause.heading,
                              text=clause.text)

    return app
