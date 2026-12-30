"""Sign-in and the data behind the screens. Every answer is filtered by the access table."""
from fastapi import Depends, FastAPI, Path, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from common.auth import ApiError, Principal, audit, current_principal, forbid, issue_token

from . import upstream
from .access import can_read, permissions, redact_claim, redact_dossier
from .assembler import assemble
from .db import AuditRow, UserRow
from .passwords import hash_password, matches
from .web_writes import may, payment_ceiling

ClaimId = Path(pattern=r"^CLM-\d{4}-\d{4}$")
_NO_SUCH_USER = hash_password("no such user")  # keeps the timing of a wrong email the same


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


def status_of(claim: dict, missing: list[str]) -> str:
    """The list filter a claim belongs to."""
    if claim["ClaimStatus"] == "closed":
        return "closed"
    decisions = claim["AdjusterDecisions"]
    if claim["ClaimStatus"] == "decided" and decisions:
        outcome = decisions[-1]["outcome"]
        if outcome in ("approve", "deny"):
            return "approved" if outcome == "approve" else "rejected"
    if missing:
        return "waiting_on_docs"
    return "new" if claim["ClaimStatus"] == "open" else "in_review"


def add_web_routes(app: FastAPI, jwt_secret: str) -> None:
    def person(principal: Principal = Depends(current_principal)) -> Principal:
        return principal

    def fetch(request: Request, principal: Principal, source: str, path: str, **kwargs):
        return upstream.call(request, principal, source, "GET", path, **kwargs).json()

    @app.post("/api/login")
    def login(request: Request, body: Login):
        email = body.email.strip().lower()
        with request.app.state.sessions() as session:
            user = session.get(UserRow, email)
        ok = matches(body.password, user.password_hash if user else _NO_SUCH_USER)
        if not (user and ok):
            audit(request, email, "none", "login_failed")
            raise ApiError(401, "invalid_login", "Wrong email or password.")
        audit(request, email, user.role, "login")
        return {"token": issue_token(jwt_secret, email, user.role),
                "user": {"email": email, "name": user.name, "role": user.role},
                "permissions": permissions(user.role)}

    @app.get("/api/claims")
    def claim_list(request: Request, principal: Principal = Depends(person)):
        """The claims assigned to the caller (the auditor sees all), with what the list shows."""
        page = fetch(request, principal, "claims", "/claims", params={"limit": 100, "offset": 0})
        rows = []
        for summary in page["items"]:
            claim_id = summary["ClaimID"]
            claim = fetch(request, principal, "claims", f"/claims/{claim_id}")
            records = fetch(request, principal, "claims", f"/claims/{claim_id}/records")
            missing = fetch(request, principal, "documents", f"/claims/{claim_id}/documents")["missing"]
            claim = redact_claim(principal, claim)
            recommendation = claim["AgentRecommendedDecision"] or {}
            row = {
                "claim_id": claim_id, "claim_date": claim["ClaimDate"],
                "loss_type": claim["IncidentDetails"]["loss_type"],
                "estimate_minor": (claim["RepairEstimate"] or {}).get("amount_minor"),
                "status": status_of(claim, missing), "missing": missing,
                "recommendation": recommendation.get("outcome") or recommendation.get("restricted"),
            }
            if can_read(principal.role, "pii"):
                row["claimant"] = (records["claimant"] or {}).get("name")
            if can_read(principal.role, "fraud"):
                row["fraud_open"] = any(f["status"] == "open" for f in records["fraud_flags"])
            rows.append(row)
        audit(request, principal.user_id, principal.role, "ok")
        return {"total": page["total"], "items": rows,
                "can_register": may(principal.role, "register")}

    @app.get("/api/claims/{claim_id}")
    def claim_detail(request: Request, claim_id: str = ClaimId,
                     principal: Principal = Depends(person)):
        """Everything on one claim that the caller's role may see. Other sections are left out."""
        dossier = assemble(request, principal, claim_id)  # entitlement is checked first
        records = fetch(request, principal, "claims", f"/claims/{claim_id}/records")
        role = principal.role
        result = redact_dossier(principal, dossier)
        result["status"] = status_of(result["claim"], dossier["computed_facts"]["missing_documents"])
        if can_read(role, "pii"):
            result["claimant"] = records["claimant"]
        if can_read(role, "payments"):
            result["payments"] = records["payments"]
        if can_read(role, "fraud"):
            result["fraud_flags"] = records["fraud_flags"]
        if can_read(role, "policy"):
            cited = (dossier["claim"]["AgentRecommendedDecision"] or {}).get("citations", [])
            visible = result["claim"]["AgentRecommendedDecision"] or {}
            result["cited_clauses"] = []
            for c in cited if "citations" in visible else []:
                if c["kind"] != "clause":
                    continue
                try:
                    result["cited_clauses"].append(fetch(
                        request, principal, "policy", f"/claims/{claim_id}/policy/clauses/{c['ref_id']}"))
                except ApiError as error:
                    if error.status != 404:  # a wrong clause ID must not hide the whole claim
                        raise
        result["actions"] = {name: may(role, name) for name in ("decide", "pay", "flag")}
        if result["actions"]["pay"]:
            paid = sum(p["amount_minor"] for p in records["payments"])
            result["payable_minor"] = max(payment_ceiling(dossier) - paid, 0)
        audit(request, role=role, user_id=principal.user_id, result="ok")
        if can_read(role, "audit"):
            result["audit_log"] = audit_entries(request, AuditRow.resource.contains(claim_id), 50)
        return result

    def audit_entries(request: Request, condition, limit: int) -> list[dict]:
        query = select(AuditRow).order_by(AuditRow.id.desc()).limit(limit)
        with request.app.state.sessions() as session:
            entries = session.scalars(query if condition is None else query.where(condition)).all()
        return [{"at": e.occurred_at, "user": e.user_id, "role": e.role, "action": e.action,
                 "resource": e.resource, "result": e.result} for e in entries]

    @app.get("/api/audit")
    def audit_log(request: Request, principal: Principal = Depends(person)):
        """Recent requests, sign-ins and refusals seen by the gateway."""
        if not can_read(principal.role, "audit"):
            forbid(request, principal)
        entries = audit_entries(request, None, 200)
        audit(request, principal.user_id, principal.role, "ok")
        return {"items": entries}
