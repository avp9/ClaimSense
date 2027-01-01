"""FastAPI application: the public front door."""
from pathlib import Path as FilePath

import httpx
from fastapi import Body, Depends, FastAPI, Header, Path, Query, Request, Response
from fastapi.responses import FileResponse

from common.auth import Principal, audit, current_principal, forbid
from common.web import base_app

from . import upstream
from .access import can_read, redact_dossier
from .assembler import assemble
from .config import Settings, load_settings
from .db import AuditRow, make_session_factory
from .ops import add_ops_routes
from .web_api import add_web_routes
from .web_writes import add_write_web_routes

ClaimId = Path(pattern=r"^CLM-\d{4}-\d{4}$")
DocumentId = Path(pattern=r"^DOC-\d{4}-\d{2}$")
ClauseId = Path(pattern=r"^CLS-[A-Z]{3}-\d{3}$")
WEB = FilePath(__file__).resolve().parent / "web"
PAGES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
PAGE_HEADERS = {"Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; frame-ancestors 'none'",
                "X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache"}


def create_app(settings: Settings | None = None,
               upstreams: dict[str, httpx.Client] | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = base_app("ClaimSense Gateway")
    app.state.jwt_secret = settings.jwt_secret
    app.state.sessions = make_session_factory(settings.database_url)
    app.state.audit_model = AuditRow
    app.state.upstreams = upstreams or {
        name: upstream.client(url, settings.service_key)
        for name, url in (("claims", settings.claims_url),
                          ("documents", settings.documents_url),
                          ("policy", settings.policy_url))}

    def relay(request: Request, principal: Principal, source: str, path: str, **kwargs):
        reply = upstream.call(request, principal, source, "GET", path, **kwargs)
        audit(request, principal.user_id, principal.role, "ok")
        return reply

    def need_policy(request: Request, principal: Principal) -> None:
        if not can_read(principal.role, "policy"):
            forbid(request, principal)

    add_web_routes(app, settings.jwt_secret)
    add_write_web_routes(app)
    add_ops_routes(app)
    for url, (name, media_type) in PAGES.items():
        app.add_api_route(url, lambda name=name, media_type=media_type: FileResponse(
            WEB / name, media_type=media_type, headers=PAGE_HEADERS), include_in_schema=False)

    @app.get("/claims")
    def list_claims(request: Request, limit: int = Query(20, ge=1, le=100),
                    offset: int = Query(0, ge=0),
                    principal: Principal = Depends(current_principal)):
        return relay(request, principal, "claims", "/claims",
                     params={"limit": limit, "offset": offset}).json()

    @app.get("/claims/{claim_id}/dossier")
    def dossier(request: Request, claim_id: str = ClaimId,
                principal: Principal = Depends(current_principal)):
        result = redact_dossier(principal, assemble(request, principal, claim_id))
        audit(request, principal.user_id, principal.role, "ok")
        return result

    @app.get("/claims/{claim_id}/documents/{document_id}/content")
    def content(request: Request, claim_id: str = ClaimId, document_id: str = DocumentId,
                principal: Principal = Depends(current_principal)):
        reply = relay(request, principal, "documents",
                      f"/claims/{claim_id}/documents/{document_id}/content")
        keep = ("content-type", "content-disposition", "x-content-type-options", "cache-control")
        return Response(reply.content,
                        headers={k: reply.headers[k] for k in keep if k in reply.headers})

    @app.get("/claims/{claim_id}/clauses")
    def search_clauses(request: Request, claim_id: str = ClaimId,
                       query: str = Query(min_length=2, max_length=500),
                       top_k: int = Query(5, ge=1, le=10),
                       principal: Principal = Depends(current_principal)):
        need_policy(request, principal)
        return relay(request, principal, "policy", f"/claims/{claim_id}/policy/clauses",
                     params={"query": query, "top_k": top_k}).json()

    @app.get("/claims/{claim_id}/clauses/{clause_id}")
    def get_clause(request: Request, claim_id: str = ClaimId, clause_id: str = ClauseId,
                   principal: Principal = Depends(current_principal)):
        need_policy(request, principal)
        return relay(request, principal, "policy",
                     f"/claims/{claim_id}/policy/clauses/{clause_id}").json()

    @app.get("/missing-documents")
    def missing_documents(request: Request,
                          principal: Principal = Depends(current_principal)):
        return relay(request, principal, "documents", "/missing-documents").json()

    @app.put("/claims/{claim_id}/agent-recommendation")
    def put_recommendation(request: Request, response: Response, claim_id: str = ClaimId,
                           body: dict = Body(...),
                           idempotency_key: str = Header(min_length=8, max_length=128),
                           principal: Principal = Depends(current_principal)):
        """Passed through unchanged; ClaimsManagement validates and enforces the role."""
        reply = upstream.call(request, principal, "claims", "PUT",
                              f"/claims/{claim_id}/agent-recommendation", json=body,
                              headers={"Idempotency-Key": idempotency_key})
        audit(request, principal.user_id, principal.role, "ok")
        if "Idempotent-Replayed" in reply.headers:
            response.headers["Idempotent-Replayed"] = reply.headers["Idempotent-Replayed"]
        return reply.json()

    return app
