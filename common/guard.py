"""The guard: ask ClaimsManagement, with the caller's own token, what the caller may see.

Anything other than a clear "yes" means no.
"""
import httpx
from fastapi import Request

from .auth import ApiError, Principal, audit
from .service_keys import HEADER, UNKNOWN_CALLER

REFUSALS = {
    401: ("unauthenticated", "A valid bearer token is required."),
    403: ("forbidden", "You are not entitled to this resource."),
    404: ("not_found", "Claim not found."),
}


def claims_http_client(base_url: str, service_key: str) -> httpx.Client:
    # trust_env=False: never send a user's token through a proxy picked up from the environment.
    return httpx.Client(base_url=base_url, timeout=5, trust_env=False,
                        headers={HEADER: service_key})


def ask_claims(request: Request, principal: Principal, path: str, params=None) -> dict:
    try:
        reply = request.app.state.claims.get(
            path, params=params,
            headers={"Authorization": request.headers["authorization"],
                     "X-Request-ID": request.state.request_id})
        if reply.status_code == 200:
            return reply.json()
        status = reply.status_code
        if status == 403 and reply.json().get("code") == UNKNOWN_CALLER:
            status = None  # our own key was rejected: a setup fault, not the user's
    except (httpx.HTTPError, ValueError):
        status = None
    if status in REFUSALS:
        code, message = REFUSALS[status]
        audit(request, principal.user_id, principal.role, code)
        raise ApiError(status, code, message)
    audit(request, principal.user_id, principal.role, "upstream_unavailable")
    raise ApiError(503, "upstream_unavailable",
                   "Cannot verify access right now. Try again.", retryable=True)
