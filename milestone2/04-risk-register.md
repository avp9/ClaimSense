# Risk Register (5 risks)

Likelihood (L) and impact (I) are rated Low / Medium / High. Score = L × I on a 1–3 scale each.

| # | Risk | L | I | Score | Mitigation | Owner | Early warning |
|---|---|---|---|---|---|---|---|
| R1 | **Model misjudges coverage or fraud** on ambiguous wording, producing a wrong recommendation that an adjuster accepts. The default model (`gpt-4o-mini`) is small and OpenAI lists it as deprecated, so weak accuracy or retirement of the model are both in this risk. It also covers retrieval misses: the pgvector search can return the wrong clauses, and the citation check only proves a cited clause was retrieved, not that the right one was | Medium | High | 6 | Every judgment cites clauses; validator rejects citations not in the retrieved set; deterministic fallback; human confirms every outcome; evaluation gate (≥90% accuracy) blocks release; ambiguous cases route to `flag`; the model name is configuration, so Week 3 measurements can move to a larger OpenAI model (cost impact in the pricing sensitivity table) and a fallback model is named in advance; LangSmith experiments compare any model change on the same 150 cases before it ships; retrieval is scored separately in the evaluation suite (is every `expected_clauses` ID in the top-k results?) and a miss blocks release like any other failure; `top_k` is configurable; the embedding model name is stored with the index, so a change triggers a re-embed and a re-run of the retrieval check | FDE | Accuracy drop in nightly eval (LangSmith experiment); rising override rate; OpenAI deprecation notice or API errors for the model name; retrieval hit rate on `expected_clauses` falls; the index was built with a different embedding model than the one configured |
| R2 | **Prompt injection or data leakage** through claim narratives or uploaded documents (instructions in text, cross-record requests), including claim text copied into LangSmith traces and sent to OpenAI | Medium | High | 6 | Document text treated as untrusted data; LangGraph nodes are given no tools, so an agent cannot fetch other claims; authorization in code before any agent; output scanned against `must_not_contain`; adversarial eval families in the gate; synthetic data only in OpenAI and LangSmith, and real data only after LangSmith is self-hosted or inputs are masked and no-training terms are confirmed | FDE / Compliance | Any adversarial eval failure; audit shows out-of-scope claim IDs; trace contains a field not on the allowed list |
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
