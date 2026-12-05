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
| `get_policy` | `GetPolicyRequest(meta, policy_id)` | `GetPolicyResponse(policy)` |
| `search_clauses` | `SearchClausesRequest(meta, policy_id, query, top_k)` | `SearchClausesResponse(hits[], retrieved_clause_ids[])` |

`Policy.status_field` is advisory. Coverage in force is computed in code from `term_start`, `term_end` and `cancelled_on`.

## Model output contract
`CoPilotRecommendation(claim_id, outcome, reasoning, citations[min 1], produced_by, confidence, needs_info[])`.
`outcome ∈ {approve, deny, flag, route}`. `produced_by ∈ {model, deterministic_fallback}`. The validator rejects any citation whose `ref_id` was not retrieved or read in this run.

## Idempotency rules for write operations
Applies to `write_decision` and `attach_dossier`.

1. **Only after confirmation.** A write is issued only after an adjuster confirms the outcome (flow F13). The model can never trigger a write.
2. **Key.** `idempotency_key = sha256(claim_id | decision_version | sha256(canonical_json(payload)))`. The caller generates it once per intended write and reuses it on every retry of that write.
3. **Same key, same payload:** the stored response is returned with `replayed=true`. No second record is created.
4. **Same key, different payload:** reject with `idempotency_conflict` (HTTP 409). Nothing is written.
5. **New decision, same claim:** increment `decision_version`. Versions are monotonic; the system rejects a version lower than the latest.
6. **Concurrency:** `if_match_etag` must match the claim's current etag. A mismatch returns `validation_error` and the claim is re-read and re-reviewed.
7. **Retention window:** keys and stored responses are kept 7 days.
8. **Retries:** retry only `retryable` errors, with backoff of 1 s, 2 s, 4 s, at most 3 attempts, using the same key.
9. **Ordering for two-write flows:** write the decision first, then the dossier. If the dossier write fails, retry it; if the decision write fails, do not write the dossier. A decision with no dossier is flagged by a reconciliation check.
10. **Audit:** every attempt, including replays and rejections, is written to the audit log with the key and result.

## Compatibility
Contracts are versioned (`v1`). Adding an optional field is non-breaking. Removing or retyping a field requires a new version and a change request.
