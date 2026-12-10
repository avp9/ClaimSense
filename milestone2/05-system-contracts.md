# Typed Input and Output Contracts

The authoritative definitions are Pydantic models in [contracts.py](contracts.py) (extra fields forbidden, immutable, money in integer cents). This page summarises them and states the idempotency rules.

## Conventions
- Every request has `meta` (request ID, Principal, timestamp). The gateway resolves the Principal and entitlement before any call.
- Every response is the success type or an `ErrorEnvelope` (`code`, `message`, `request_id`, `retryable`). A `forbidden` error never contains claim data.
- Dates are ISO `date`; timestamps are UTC; money is `Money(amount_minor, currency)`.

## 1. Claims management
| Operation | Kind | Input | Output | Errors |
|---|---|---|---|---|
| `get_claim` | Read | `GetClaimRequest(meta, claim_id)` | `GetClaimResponse(claim, etag)` | forbidden, not_found, upstream_unavailable |
| `write_decision` | **Write** | `WriteDecisionRequest(meta, idempotency_key, claim_id, decision_version, outcome, confirmed_by_user_id, confirmed_at, payout_estimate, reasoning_summary, citation_ids, if_match_etag)` | `WriteDecisionResponse(claim_id, decision_record_id, decision_version, replayed, recorded_at)` | idempotency_conflict, validation_error, upstream_unavailable |

## 2. Document store
| Operation | Kind | Input | Output |
|---|---|---|---|
| `list_documents` | Read | `ListDocumentsRequest(meta, claim_id)` | `ListDocumentsResponse(claim_id, documents[], expected_kinds_missing[])` |
| `get_document` | Read | `GetDocumentRequest(meta, claim_id, document_id)` | `GetDocumentResponse(document{ref, text, document_date, sha256})` |
| `attach_dossier` | **Write** | `AttachDossierRequest(meta, idempotency_key, claim_id, decision_version, dossier_json, dossier_sha256)` | `AttachDossierResponse(document_id, replayed)` |

Document `text` is untrusted content. It is passed to agents as quoted data and never as instructions.

## 3. Policy administration (read only)
| Operation | Input | Output |
|---|---|---|
| `get_policy` | `GetPolicyRequest(meta, claim_id)` | `GetPolicyResponse(claim_id, policy, incident_date, in_force_on_incident_date, not_in_force_reason)` |
| `search_clauses` | `SearchClausesRequest(meta, claim_id, query, top_k)` | `SearchClausesResponse(claim_id, policy_id, hits[], retrieved_clause_ids[])` |

`Policy.status_field` is advisory. Coverage in force is computed in code from `term_start`, `term_end` and `cancelled_on`.

## Model output contract
`CoPilotRecommendation(claim_id, outcome, reasoning, citations[min 1], produced_by, confidence, needs_info[], model_name?, trace_id?)`.
`outcome ∈ {approve, deny, flag, route}`. `produced_by ∈ {model, deterministic_fallback}`. The validator rejects any citation whose `ref_id` was not retrieved or read in this run.

How this works with the stack:
- **Structured output.** The Drafter node is a LangGraph node that asks OpenAI `gpt-4o-mini` (named in configuration, for example `CLAIMSENSE_MODEL`) for structured output against this schema. The state passed between the four nodes is also a typed Pydantic model.
- **The provider's schema mode may not enforce every constraint** (for example the minimum of one citation). The validator re-checks the shape after parsing, so a missing citation is rejected there and not trusted to the model.
- **`model_name`** records the exact model used, so results can be compared when the model is changed. It is empty when `produced_by` is `deterministic_fallback`.
- **`trace_id`** is the LangSmith run ID, so an audit entry can be linked to the full trace. Traces carry claim text, so they follow the same synthetic-data-only rule as the model API.
- **Fallback triggers.** The deterministic fallback is used if the model call fails after 2 retries (rate limit, timeout, or the model name no longer available), if the output fails schema validation, or if any citation was not retrieved in this run.

## Idempotency rules for write operations
Applies to `write_decision` and `attach_dossier`.

1. **Only after confirmation.** A write is issued only after an adjuster confirms the outcome (flow F13). The model can never trigger a write.
2. **Key.** `idempotency_key = sha256(claim_id | decision_version | sha256(canonical_json(payload)))`. The caller generates it once per intended write and reuses it on every retry of that write. Keys and stored responses live in PostgreSQL with a unique constraint on the key, and the check and insert run in one transaction, so two concurrent retries cannot both write.
3. **Same key, same payload:** the stored response is returned with `replayed=true`. No second record is created.
4. **Same key, different payload:** reject with `idempotency_conflict` (HTTP 409). Nothing is written.
5. **New decision, same claim:** increment `decision_version`. Versions are monotonic; the system rejects a version lower than the latest.
6. **Concurrency:** `if_match_etag` must match the claim's current etag. A mismatch returns `validation_error` and the claim is re-read and re-reviewed.
7. **Retention window:** keys and stored responses are kept 7 days.
8. **Retries:** retry only `retryable` errors, with backoff of 1 s, 2 s, 4 s, at most 3 attempts, using the same key.
9. **Ordering for two-write flows:** write the decision first, then the dossier. If the dossier write fails, retry it; if the decision write fails, do not write the dossier. A decision with no dossier is flagged by a reconciliation check.
10. **Audit:** every attempt, including replays and rejections, is written to the audit log with the key and result.

## Compatibility
Contracts are versioned (`v1`). Adding an optional field is non-breaking (`model_name` and `trace_id` were added this way). Removing or retyping a field requires a new version and a change request.
