"""JWT bearer authentication and the audit trail, shared by every service.

Each app sets app.state.jwt_secret, app.state.sessions and app.state.audit_model.
"""
from dataclasses import dataclass
from datetime import timedelta

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import JWT_ALGORITHM, JWT_AUDIENCE, JWT_ISSUER
from .db import utcnow

ROLES = {"intake", "adjuster", "fraud_investigator", "customer_service", "auditor", "agent_service"}
bearer = HTTPBearer(auto_error=False)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, retryable: bool = False):
        self.status, self.code, self.message, self.retryable = status, code, message, retryable


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: str


def issue_token(secret: str, user_id: str, role: str, minutes: int = 60) -> str:
    now = utcnow()
    payload = {"sub": user_id, "role": role, "iat": now, "exp": now + timedelta(minutes=minutes),
               "iss": JWT_ISSUER, "aud": JWT_AUDIENCE}
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def audit(request: Request, user_id: str, role: str, result: str) -> None:
    """Written in its own transaction so refusals are kept even when the request fails."""
    with request.app.state.sessions.begin() as session:
        session.add(request.app.state.audit_model(
            request_id=request.state.request_id, user_id=user_id[:64], role=role[:20],
            action=request.method, resource=request.url.path[:200], result=result))


def current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Principal:
    try:
        if credentials is None:
            raise jwt.InvalidTokenError("missing token")
        payload = jwt.decode(
            credentials.credentials, request.app.state.jwt_secret,
            algorithms=[JWT_ALGORITHM], audience=JWT_AUDIENCE, issuer=JWT_ISSUER,
            options={"require": ["exp", "sub", "role", "iss", "aud"]},
        )
        if payload["role"] not in ROLES:
            raise jwt.InvalidTokenError("unknown role")
    except jwt.InvalidTokenError:
        audit(request, "anonymous", "none", "unauthenticated")
        raise ApiError(401, "unauthenticated", "A valid bearer token is required.")
    return Principal(user_id=payload["sub"], role=payload["role"])


def forbid(request: Request, principal: Principal) -> None:
    audit(request, principal.user_id, principal.role, "forbidden")
    raise ApiError(403, "forbidden", "You are not entitled to this resource.")
