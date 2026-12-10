"""Claim entitlement for ClaimsManagement. Token and audit code lives in common/auth.py."""
from fastapi import Request

from common.auth import (ROLES, ApiError, Principal, audit, current_principal, forbid,
                         issue_token)

from .db import ClaimAccessRow

__all__ = ["ROLES", "ApiError", "Principal", "audit", "current_principal", "forbid",
           "issue_token", "require_claim_access"]


def require_claim_access(request: Request, principal: Principal, claim_id: str) -> None:
    """Runs before the claim is looked up, so a refusal does not reveal whether it exists."""
    if principal.role == "auditor":
        return
    with request.app.state.sessions() as session:
        granted = session.get(ClaimAccessRow, (principal.user_id, claim_id))
    if granted is None:
        forbid(request, principal)
