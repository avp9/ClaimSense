# ClaimSense AI: Engagement Charter

**Client:** ClaimSense AI (insurer; all data synthetic)
**Engagement:** 5-week forward-deployed build, discovery to handover
**Prepared by:** Abhijit Pawar, forward deployed engineer · **Date:** 20261121 · **Version:** 1.0

## 1. Problem
ClaimSense AI's motor adjusters handle the first pass of every claim by hand. One adjuster opens three systems, cross-checks them, assesses fraud, total-loss and injury exposure, and writes the first decision. This causes three problems:
1. **Slow:** the first pass takes hours, and the queue waits on one pair of hands.
2. **Inconsistent and unauditable:** two adjusters reach different decisions on the same file, and the reasoning lives in an inbox, not a record.
3. **Blunt fraud referral:** referral fires on a score threshold, so a 2:14 AM unwitnessed loss with a contradictory medical note looks like any other claim. Coverage turns on policy wording, and fraud turns on narrative consistency across documents, so a rule table cannot resolve either.

**Bottleneck we are removing:** the manual first-pass read of the file and its decision draft.

## 2. Objective
Build a claims adjudication co-pilot that, given a claim, returns a **first decision** (approve, flag, route, deny), the **reasoning**, and the **evidence cited**, in minutes. A licensed adjuster confirms every outcome. If the requesting user is not entitled to the claim, the system refuses and returns no claim data.

## 3. Client systems and integration points
| # | System | What it holds | Integration point (read/write) |
|---|--------|---------------|--------------------------------|
| 1 | **Claims management** | Notice of loss, incident details, claim status, history, adjuster decisions | Read claim record via authenticated API. Write the draft decision and audit reference only after adjuster confirmation. Writes are idempotent. |
| 2 | **Document store** | Police report, photos, repair estimates, medical notes | Read documents by claim ID through a guarded document service. Missing documents are reported to the adjuster. |
| 3 | **Policy administration** | Policy terms, effective and expiry dates, coverage clauses, status | Read policy record and clause corpus for retrieval. The status field is treated as potentially stale and verified against the policy period. |

All three are reached only through a participant-owned service with authentication. No agent touches a client system directly.

## 4. Scope
**In scope:** read and assemble the file, ground coverage in policy clauses, assess fraud, total-loss and injury risk, draft a cited decision, access control, audit trail, evaluation suite, dashboard and runbook.
**Out of scope:** paying claims, settlement or payout execution, production or personally identifiable data, underwriting, customer-facing communication.

## 5. Fixed design constraints
1. **Deterministic code** performs identity, access control, policy dates and all monetary calculation. A model never does these.
2. **Judgment is delegated to a model and is cited.** Every judgment states the evidence it relied on.
3. **Synthetic data only** at every stage.
4. **A human adjuster confirms every outcome.** The system recommends and never decides.

## 6. Success measures (summary; detail in the success-criteria document)
Decision accuracy, pipeline latency, adjuster confirmation rate, fraud routing accuracy. Each has a numeric target and measurement method.

## 7. Timeline
Week 1 Discovery · Week 2 SoW, architecture, pricing · Week 3 Build · Week 4 Integration and access control · Week 5 Evaluation, reliability, handover.

## 8. Assumptions and risks
- Synthetic fixtures stand in for all three systems.
- Policy clause corpus is available and searchable.
- Adjusters will review output; adoption depends on trust in the cited reasoning.
- Top risk: model errors on ambiguous policy wording, mitigated by citations and human confirmation.
