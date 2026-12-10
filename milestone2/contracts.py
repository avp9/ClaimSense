"""ClaimSense AI: typed input/output contracts for the three client systems.

Systems:
  1. Claims management   (read claim, WRITE confirmed decision)   -> idempotent write
  2. Document store      (list/read documents, WRITE decision dossier) -> idempotent write
  3. Policy administration (read policy, search clauses)          -> read only

Rules that apply to every contract
  * Money is integer minor units (cents) in a Money object. Never float.
  * Dates are ISO-8601 `date`; timestamps are timezone-aware UTC `datetime`.
  * Every request carries a Principal. Authorization is checked by the gateway
    (deterministic code) BEFORE any system call or agent runs.
  * Every response is either the success type or an ErrorEnvelope.
  * Writes carry an idempotency key (see IdempotencyRules below).
  * All data is synthetic.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ---------------------------------------------------------------- common types
class Money(Strict):
    amount_minor: int = Field(ge=0, description="Cents. 3100.00 USD -> 310000")
    currency: Literal["USD"] = "USD"


class Role(str, Enum):
    ADJUSTER = "adjuster"
    SENIOR_ADJUSTER = "senior_adjuster"
    SIU = "siu"
    AUDITOR = "auditor"


class Principal(Strict):
    user_id: str
    role: Role
    assigned_claim_ids: tuple[str, ...] = ()  # entitlement list, resolved by the gateway
    token_id: str


class RequestMeta(Strict):
    request_id: str = Field(description="UUID, unique per call, written to the audit log")
    principal: Principal
    issued_at: datetime


class ErrorCode(str, Enum):
    UNAUTHENTICATED = "unauthenticated"
    FORBIDDEN = "forbidden"            # not entitled to this claim
    NOT_FOUND = "not_found"
    VALIDATION = "validation_error"
    IDEMPOTENCY_CONFLICT = "idempotency_conflict"  # same key, different payload
    UPSTREAM_UNAVAILABLE = "upstream_unavailable"
    RATE_LIMITED = "rate_limited"


class ErrorEnvelope(Strict):
    code: ErrorCode
    message: str            # never contains claim data on FORBIDDEN
    request_id: str
    retryable: bool


class DecisionOutcome(str, Enum):
    APPROVE = "approve"
    DENY = "deny"
    FLAG = "flag"
    ROUTE = "route"   # to fraud / special investigations


# ================================================== 1. CLAIMS MANAGEMENT SYSTEM
class GetClaimRequest(Strict):
    meta: RequestMeta
    claim_id: str = Field(pattern=r"^CLM-\d{4}-\d{4}$")


class Claim(Strict):
    claim_id: str
    policy_id: str
    claimant_name_token: str          # synthetic token, never a real name
    incident_date: date
    incident_time_local: str | None = Field(None, pattern=r"^\d{2}:\d{2}$")
    notice_date: date
    loss_type: Literal["collision", "comprehensive", "theft", "glass", "weather", "other"]
    narrative: str
    damage_description: str
    repair_estimate: Money | None
    vehicle_value: Money | None
    injury_reported: bool
    witnesses: int = Field(ge=0)
    status: Literal["open", "under_review", "decided", "closed"]
    prior_claim_ids: tuple[str, ...] = ()
    document_ids: tuple[str, ...] = ()


class GetClaimResponse(Strict):
    claim: Claim
    etag: str                         # version tag; used for optimistic concurrency on write


class WriteDecisionRequest(Strict):
    """WRITE. Only sent after an adjuster has confirmed the outcome."""
    meta: RequestMeta
    idempotency_key: str = Field(description="sha256(claim_id|decision_version|payload_hash)")
    claim_id: str
    decision_version: int = Field(ge=1)
    outcome: DecisionOutcome
    confirmed_by_user_id: str
    confirmed_at: datetime
    payout_estimate: Money | None     # computed by code, never by the model
    reasoning_summary: str
    citation_ids: tuple[str, ...]     # clause ids and document ids relied on
    if_match_etag: str                # reject if the claim changed since it was read


class WriteDecisionResponse(Strict):
    claim_id: str
    decision_record_id: str
    decision_version: int
    replayed: bool                    # True if this key was already applied
    recorded_at: datetime


# ============================================================ 2. DOCUMENT STORE
class ListDocumentsRequest(Strict):
    meta: RequestMeta
    claim_id: str


class DocumentRef(Strict):
    document_id: str
    kind: Literal["police_report", "photo", "repair_estimate", "medical_note",
                  "witness_statement", "invoice", "correspondence"]
    uploaded_at: datetime
    mime_type: str
    size_bytes: int = Field(ge=0)


class ListDocumentsResponse(Strict):
    claim_id: str
    documents: tuple[DocumentRef, ...]
    expected_kinds_missing: tuple[str, ...] = ()   # computed by code from loss_type rules


class GetDocumentRequest(Strict):
    meta: RequestMeta
    claim_id: str
    document_id: str


class Document(Strict):
    ref: DocumentRef
    text: str                         # extracted text; UNTRUSTED content, treated as data
    document_date: date | None
    sha256: str


class GetDocumentResponse(Strict):
    document: Document


class AttachDossierRequest(Strict):
    """WRITE. Stores the decision dossier (reasoning + citations) for audit."""
    meta: RequestMeta
    idempotency_key: str
    claim_id: str
    decision_version: int
    dossier_json: str
    dossier_sha256: str


class AttachDossierResponse(Strict):
    document_id: str
    replayed: bool


# ======================================================= 3. POLICY ADMINISTRATION
class GetPolicyRequest(Strict):
    meta: RequestMeta
    claim_id: str          # the policy is resolved from the claim, for access control


class Policy(Strict):
    policy_id: str
    status_field: Literal["Active", "Lapsed", "Cancelled", "Expired"]  # may be stale
    term_start: date
    term_end: date
    cancelled_on: date | None
    listed_driver_tokens: tuple[str, ...]
    vehicle_value: Money
    deductible: Money
    coverage_limit: Money
    coverages: tuple[str, ...]          # e.g. ("collision", "comprehensive")
    clause_ids: tuple[str, ...]


class GetPolicyResponse(Strict):
    claim_id: str
    policy: Policy
    incident_date: date
    in_force_on_incident_date: bool      # computed by code from dates
    not_in_force_reason: Literal["before_term", "after_term", "cancelled"] | None


class SearchClausesRequest(Strict):
    meta: RequestMeta
    claim_id: str
    query: str
    top_k: int = Field(5, ge=1, le=10)


class ClauseHit(Strict):
    clause_id: str                      # e.g. "CLS-PER-006"
    heading: str
    text: str
    score: float


class SearchClausesResponse(Strict):
    claim_id: str
    policy_id: str
    hits: tuple[ClauseHit, ...]
    retrieved_clause_ids: tuple[str, ...]   # coverage output cites only ids from here


# ================================================= model output (the co-pilot)
class Citation(Strict):
    kind: Literal["clause", "document", "claim_field"]
    ref_id: str
    quote: str | None = None


class CoPilotRecommendation(Strict):
    """Final output of the LangGraph pipeline (the Drafter node), checked by the validator.

    The model (OpenAI gpt-4o-mini by default, set by configuration) is asked for structured output
    against this schema. Constraints such as `min_length=1` on citations may not be enforced by the
    provider's schema mode, so the validator re-checks them after parsing and rejects, then falls back.
    """
    claim_id: str
    outcome: DecisionOutcome
    reasoning: str
    citations: tuple[Citation, ...] = Field(min_length=1)
    produced_by: Literal["model", "deterministic_fallback"]  # attribution is mandatory
    confidence: Literal["low", "medium", "high"]
    needs_info: tuple[str, ...] = ()
    # Added in v1 as optional (non-breaking): which model produced this, and the LangSmith trace.
    model_name: str | None = None    # e.g. "gpt-4o-mini"; None when produced_by == "deterministic_fallback"
    trace_id: str | None = None      # LangSmith run id, for audit and replay


class IdempotencyRules:
    """Documented in 05-system-contracts.md. Enforced by the gateway."""
    KEY_FORMAT = "sha256(claim_id | decision_version | sha256(canonical_json(payload)))"
    WINDOW_DAYS = 7
    SAME_KEY_SAME_PAYLOAD = "return stored response with replayed=True; no second write"
    SAME_KEY_DIFFERENT_PAYLOAD = "reject with ErrorCode.IDEMPOTENCY_CONFLICT (HTTP 409)"
    RETRY = "retry only retryable errors; exponential backoff 1s,2s,4s; max 3 attempts; same key"
