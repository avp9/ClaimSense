"""Calls to the three services, carrying the user's token and the gateway's key."""
import httpx
from fastapi import Request

from common.auth import ApiError, Principal, audit
from common.service_keys import HEADER

NAMES = {"claims": "ClaimsManagement", "documents": "DocumentStore",
         "policy": "the policy service"}
PASSED_ON = {401, 403, 404, 409, 422}  # answers about the user's request


def client(base_url: str, service_key: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=10, trust_env=False,
                        headers={HEADER: service_key})


def call(request: Request, principal: Principal, source: str, method: str, path: str,
         headers: dict | None = None, **kwargs) -> httpx.Response:
    """Returns only successful responses; everything else raises. Never returns partial data."""
    try:
        reply = request.app.state.upstreams[source].request(
            method, path, **kwargs,
            headers={"Authorization": request.headers["authorization"],
                     "X-Request-ID": request.state.request_id, **(headers or {})})
        if reply.status_code == 200:
            return reply
        error = reply.json() if reply.status_code in PASSED_ON else {}
        code = error.get("code")
    except (httpx.HTTPError, ValueError):
        reply, error, code = None, {}, None
    if code and code != "unknown_caller":
        audit(request, principal.user_id, principal.role, code)
        raise ApiError(reply.status_code, code, error["message"])
    audit(request, principal.user_id, principal.role, "upstream_unavailable")
    raise ApiError(503, "upstream_unavailable",
                   f"Could not get a response from {NAMES[source]}. Try again.", retryable=True)
