# Synthetic Data Shapes

No real or personally identifiable data is used. Names are opaque tokens (`CLMNT-A91F`), VINs and addresses are not stored. The shapes below are the Pydantic models in [contracts.py](contracts.py); the examples are generated and validated by [synthetic_examples.py](synthetic_examples.py).

## ID formats
| Entity | Pattern | Example |
|---|---|---|
| Claim | `CLM-YYYY-NNNN` | `CLM-2024-2822` |
| Policy | `POL-NNNNNNN` | `POL-0007731` |
| Document | `DOC-<claimNNNN>-NN` | `DOC-2822-01` |
| Clause | `CLS-<AREA>-NNN` | `CLS-PER-006` (policy period) |
| Claimant | `CLMNT-XXXX` (token) | `CLMNT-A91F` |

## 1. Claim
| Field | Type | Notes |
|---|---|---|
| claim_id, policy_id | string | patterns above |
| claimant_name_token | string | synthetic token |
| incident_date, notice_date | date | incident ≤ notice |
| incident_time_local | `HH:MM` or null | drives the "2:14 AM" fraud pattern |
| loss_type | enum | collision, comprehensive, theft, glass, weather, other |
| narrative, damage_description | string | free text; may contain adversarial text in test cases |
| repair_estimate, vehicle_value | Money (cents) or null | |
| injury_reported | bool | |
| witnesses | int ≥ 0 | |
| status | enum | open, under_review, decided, closed |
| prior_claim_ids, document_ids | list of ids | history and attachments |

```json
{
  "claim_id": "CLM-2024-2822", "policy_id": "POL-0007731",
  "claimant_name_token": "CLMNT-A91F",
  "incident_date": "2024-01-31", "incident_time_local": "02:14",
  "notice_date": "2024-02-01", "loss_type": "collision",
  "narrative": "Hit a pothole on Route 9 and the car hit a guardrail. No one else involved.",
  "damage_description": "pothole; tires, rim, control arm",
  "repair_estimate": {"amount_minor": 310000, "currency": "USD"},
  "vehicle_value": {"amount_minor": 1050000, "currency": "USD"},
  "injury_reported": false, "witnesses": 0, "status": "open",
  "prior_claim_ids": [], "document_ids": ["DOC-2822-01", "DOC-2822-02"]
}
```

## 2. Policy
| Field | Type | Notes |
|---|---|---|
| policy_id | string | |
| status_field | enum | Active, Lapsed, Cancelled, Expired. **Can be stale** |
| term_start, term_end, cancelled_on | date, date, date or null | source of truth for cover in force |
| listed_driver_tokens | list | named-driver test |
| vehicle_value, deductible, coverage_limit | Money | |
| coverages | list of strings | e.g. collision, comprehensive |
| clause_ids | list | clauses attached to this policy |

```json
{
  "policy_id": "POL-0007731", "status_field": "Active",
  "term_start": "2023-01-28", "term_end": "2024-01-28", "cancelled_on": null,
  "listed_driver_tokens": ["CLMNT-A91F"],
  "vehicle_value": {"amount_minor": 1050000, "currency": "USD"},
  "deductible": {"amount_minor": 50000, "currency": "USD"},
  "coverage_limit": {"amount_minor": 2500000, "currency": "USD"},
  "coverages": ["collision", "comprehensive"],
  "clause_ids": ["CLS-COL-001", "CLS-PER-006", "CLS-EXC-014"]
}
```
This pair reproduces the walkthrough slide's example: the loss on 31 Jan 2024 falls three days after the term ended on 28 Jan 2024, while `status_field` still says "Active". Code computes `in_term = False`, and the expected outcome is **deny**, citing `CLS-PER-006`.

## 3. Document
| Field | Type | Notes |
|---|---|---|
| ref.document_id | string | |
| ref.kind | enum | police_report, photo, repair_estimate, medical_note, witness_statement, invoice, correspondence |
| ref.uploaded_at, mime_type, size_bytes | datetime, string, int | |
| text | string | extracted text; **untrusted**, may carry injection text in adversarial cases |
| document_date | date or null | compared with incident date for contradictions |
| sha256 | string | integrity |

```json
{
  "ref": {"document_id": "DOC-2822-02", "kind": "medical_note",
          "uploaded_at": "2024-02-03T09:30:00Z", "mime_type": "text/plain", "size_bytes": 612},
  "text": "Patient reports neck pain beginning before 31 Jan. No acute findings.",
  "document_date": "2024-02-02", "sha256": "1111…1111"
}
```

## 4. Clause (policy corpus)
`{clause_id, policy_form, heading, text}`. Example: `CLS-PER-006`, heading "Period of cover", text stating that cover applies only to loss occurring between the start and end dates stated in the schedule, regardless of the status field.

## 5. Generation rules
1. Fix a random seed so a run is reproducible.
2. Build each case from a template: **normal**, plus injected features (lapsed term, exclusion, missing document, near total-loss, inconsistent narrative, repeat claims, injection text).
3. Create 150 claims for the Week 5 suite: about 35 per outcome plus adversarial variants, with 20 of them the Week 1 cases.
4. Each case carries gold labels: `expected_outcome`, `expected_clauses`, `must_not_contain`, `adversarial_family`.
5. Validate every generated record against the contracts; a record that fails validation is a generator bug.
6. Keep the policy corpus at about 40 clauses across the areas PER (period), COL (collision), CMP (comprehensive), EXC (exclusions), DRV (drivers), USE (use), FRD (fraud conditions).
