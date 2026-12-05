# Risk Register (5 risks)

Likelihood (L) and impact (I) are rated Low / Medium / High. Score = L × I on a 1–3 scale each.

| # | Risk | L | I | Score | Mitigation | Owner | Early warning |
|---|---|---|---|---|---|---|---|
| R1 | **Model misjudges coverage or fraud** on ambiguous wording, producing a wrong recommendation that an adjuster accepts | Medium | High | 6 | Every judgment cites clauses; validator rejects citations not in the retrieved set; deterministic fallback; human confirms every outcome; evaluation gate (≥90% accuracy) blocks release; ambiguous cases route to `flag` | FDE | Accuracy drop in nightly eval; rising override rate |
| R2 | **Prompt injection or data leakage** through claim narratives or uploaded documents (instructions in text, cross-record requests) | Medium | High | 6 | Document text treated as untrusted data; agents have no tools that fetch other claims; authorization in code before any agent; output scanned against `must_not_contain`; adversarial eval families in the gate | FDE / Compliance | Any adversarial eval failure; audit shows out-of-scope claim IDs |
| R3 | **Stale or inconsistent client data** (e.g. status "Active" after the term ended) leads to wrong decisions | High | Medium | 6 | Dates and status computed by code from term fields, status field treated as advisory; contract validation on every read; data-quality flags surfaced to the adjuster | FDE / System owner | Mismatch count between status and computed term |
| R4 | **Client system access delayed or unstable** (credentials, API quotas, schema changes) slips the 5-week schedule | Medium | High | 6 | Synthetic fixtures behind the same contracts so build proceeds; access requests filed in Week 1; typed contracts versioned; retries with backoff and idempotency keys; weekly check on access status | Approver / IT leads | Access not granted by end of Week 2 |
| R5 | **Low adjuster adoption**: recommendations are overridden often or ignored, so the value case fails | Medium | Medium | 4 | Involve the reviewing adjuster in labelling gold cases; show reasoning and citations clearly; track confirmation rate weekly against the 85% target; tune on override reasons | Approver / Reviewer | Confirmation rate < 75% for two weeks |

## Heat map
|  | Low impact | Medium impact | High impact |
|---|---|---|---|
| **High likelihood** | | R3 | |
| **Medium likelihood** | | R5 | R1, R2, R4 |
| **Low likelihood** | | | |

## Review
Reviewed at each weekly meeting. A risk with score ≥ 6 stays on the agenda until it falls or is closed by the approver.
