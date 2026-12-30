"""The write actions on the screens. The access table says who; code works out what is allowed."""
from datetime import date
from typing import Literal

from fastapi import Depends, FastAPI, Header, Path, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from common.auth import ApiError, Principal, audit, current_principal, forbid

from . import upstream
from .access import permissions
from .assembler import assemble
from .db import UserRow

ClaimId = Path(pattern=r"^CLM-\d{4}-\d{4}$")
PIPELINE_USER = "agent-1"  # so the AI pipeline can review a new claim
# (role, area of the access table) for each action
ACTIONS = {"register": ("intake", "claims"), "decide": ("adjuster", "claims"),
           "pay": ("adjuster", "payments"), "flag": ("fraud_investigator", "fraud")}


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Claimant(Form):
    name: str
    email: str
    phone: str
    address: str


class Incident(Form):
    incident_date: date
    incident_time_local: str | None = None
    loss_type: Literal["collision", "comprehensive", "theft", "glass", "weather", "other"]
    location: str = Field(min_length=2, max_length=200)
    narrative: str = Field(min_length=10, max_length=2000)
    damage_description: str = Field(min_length=2, max_length=500)
    injury_reported: bool
    witnesses: int = Field(ge=0, le=100)


class ClaimForm(Form):
    policy_id: str = Field(pattern=r"^POL-\d{7}$")
    claimant: Claimant
    incident: Incident
    repair_estimate_minor: int | None = Field(None, ge=0, le=100_000_000)


class DecisionForm(Form):
    outcome: Literal["approve", "deny", "flag", "route"]
    reasoning: str = Field(min_length=5, max_length=2000)


class PaymentForm(Form):
    amount_minor: int = Field(gt=0)
    status: Literal["pending", "paid"]


class FlagForm(Form):
    action: Literal["raise", "clear"]
    reason: str = Field(min_length=5, max_length=1000)


def may(role: str, action: str) -> bool:
    wanted, area = ACTIONS[action]
    return role == wanted and permissions(role)[area] == "W"


def payment_ceiling(dossier: dict) -> int:
    """The least of estimate, vehicle value and cover limit, less the deductible."""
    estimate = dossier["claim"]["RepairEstimate"]
    policy = dossier["policy"]
    if estimate is None:
        return 0
    most = min(estimate["amount_minor"], policy["vehicle_value"]["amount_minor"],
               policy["coverage_limit"]["amount_minor"])
    return max(most - policy["deductible"]["amount_minor"], 0)


def add_write_web_routes(app: FastAPI) -> None:
    Key = Header(min_length=8, max_length=128)

    def allow(request: Request, principal: Principal, action: str) -> None:
        if not may(principal.role, action):
            forbid(request, principal)

    def users_with(request: Request, *roles: str) -> list[str]:
        with request.app.state.sessions() as session:
            return list(session.scalars(select(UserRow.email).where(UserRow.role.in_(roles))))

    def send(request: Request, principal: Principal, path: str, key: str, body: dict) -> dict:
        reply = upstream.call(request, principal, "claims", "POST", path, json=body,
                              headers={"Idempotency-Key": key})
        audit(request, principal.user_id, principal.role, "ok")
        return reply.json()

    @app.post("/api/claims")
    def register(request: Request, form: ClaimForm, idempotency_key: str = Key,
                 principal: Principal = Depends(current_principal)):
        allow(request, principal, "register")
        holder = upstream.call(request, principal, "policy", "GET",
                               f"/policies/{form.policy_id}/holder").json()
        body = {**form.model_dump(mode="json"), "policy_holder_token": holder["holder_token"],
                "assignees": [*users_with(request, "adjuster", "customer_service"), PIPELINE_USER]}
        return send(request, principal, "/claims", idempotency_key, body)

    @app.post("/api/claims/{claim_id}/decision")
    def decide(request: Request, form: DecisionForm, claim_id: str = ClaimId,
               idempotency_key: str = Key, principal: Principal = Depends(current_principal)):
        allow(request, principal, "decide")
        dossier = assemble(request, principal, claim_id)  # entitlement is checked here
        facts = dossier["computed_facts"]
        if form.outcome == "approve" and not facts["in_force_on_incident_date"]:
            audit(request, principal.user_id, principal.role, "conflict")
            raise ApiError(409, "conflict",
                           "The policy was not in force on the incident date, so this cannot be approved.")
        investigators = users_with(request, "fraud_investigator") if form.outcome == "route" else []
        return send(request, principal, f"/claims/{claim_id}/decisions", idempotency_key,
                    {**form.model_dump(), "investigators": investigators})

    @app.post("/api/claims/{claim_id}/payment")
    def pay(request: Request, form: PaymentForm, claim_id: str = ClaimId,
            idempotency_key: str = Key, principal: Principal = Depends(current_principal)):
        allow(request, principal, "pay")
        ceiling = payment_ceiling(assemble(request, principal, claim_id))
        return send(request, principal, f"/claims/{claim_id}/payments", idempotency_key,
                    {**form.model_dump(), "ceiling_minor": ceiling})

    @app.post("/api/claims/{claim_id}/fraud-flag")
    def flag(request: Request, form: FlagForm, claim_id: str = ClaimId,
             idempotency_key: str = Key, principal: Principal = Depends(current_principal)):
        allow(request, principal, "flag")
        return send(request, principal, f"/claims/{claim_id}/fraud-flags", idempotency_key,
                    form.model_dump())
