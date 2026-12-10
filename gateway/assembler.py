"""Build one dossier from the three services. All or nothing."""
from fastapi import Request

from common.auth import Principal

from .facts import calculate
from .upstream import call

TEXT_LIMIT = 20_000


def assemble(request: Request, principal: Principal, claim_id: str) -> dict:
    get = lambda source, path: call(request, principal, source, "GET", path)
    claim = get("claims", f"/claims/{claim_id}").json()  # access is checked here first
    listing = get("documents", f"/claims/{claim_id}/documents").json()
    policy = get("policy", f"/claims/{claim_id}/policy").json()

    documents = []
    for ref in listing["documents"]:
        text, truncated = None, False
        if ref["mime_type"] == "text/plain":
            body = get("documents",
                       f"/claims/{claim_id}/documents/{ref['document_id']}/content").text
            text, truncated = body[:TEXT_LIMIT], len(body) > TEXT_LIMIT
        documents.append({**ref, "untrusted_text": text, "text_truncated": truncated})

    return {
        "claim": claim,
        "documents": documents,
        "policy": policy["policy"],
        "computed_facts": calculate(claim, policy, listing["missing"], documents),
    }
