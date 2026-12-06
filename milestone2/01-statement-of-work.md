# Statement of Work: ClaimSense AI Claims Adjudication Co-Pilot

**Client:** ClaimSense AI (motor insurer; all data synthetic) · **Provider:** Abhijit Pawar, Forward Deployed Engineer
**SoW ref:** CS-SOW-001 · **Date:** 20261203 · **Term:** 5 weeks from kickoff · **Fee:** see `03-pricing-model.md`

## 1. Purpose
Cut the first pass on a motor claim from hours to minutes, record the reasoning, and keep a licensed adjuster accountable for every outcome. The provider will build, deploy and hand over a claims adjudication co-pilot that reads a claim across three client systems and returns a first decision with cited reasoning.

## 2. Scope
**In scope**
1. A four-agent pipeline (read the file, check coverage, assess risk, draft the decision) on LangGraph with strictly typed outputs, calling OpenAI `gpt-4o-mini` (the model name is a configuration setting) and `text-embedding-3-small` for clause retrieval, traced and evaluated in LangSmith.
2. Four decision outcomes: **approve, deny, flag, route** (route = to fraud / special investigations). Every outcome is a recommendation that an adjuster confirms.
3. Integration with three client systems: claims management, document store, policy administration (contracts in `05-system-contracts.md`).
4. Retrieval over the policy clause corpus (pgvector on PostgreSQL), with clause identifiers cited in every coverage judgment.
5. Deterministic code for identity, access control, policy dates and all monetary calculation, run before any agent.
6. An authenticated Python service (FastAPI, Pydantic contracts), audit trail, adjuster console, evaluation suite (150 cases), CI with an evaluation gate, AWS deployment, operational dashboard, incident drill, runbook and handover pack.

**Technology baseline.** Python 3.11+, FastAPI, Pydantic v2, LangGraph, LangSmith, OpenAI `gpt-4o-mini` and `text-embedding-3-small`, PostgreSQL with pgvector, Docker, and AWS (ECR, ECS Fargate, ALB, Secrets Manager, CloudWatch, S3 with object lock), with GitHub Actions for CI. The full list, with choices still open, is in the Tech stack section of `02-architecture.md`.

**Out of scope:** paying or settling claims; underwriting; customer-facing messaging; production or personally identifiable data; integration with systems beyond the three named; model fine-tuning; changing the model provider (switching between OpenAI models is a configuration change and is in scope); 24/7 support after handover (optional retainer in the pricing model).

## 3. Deliverables by week
| Week | Deliverable |
|---|---|
| 1 | Charter, RACI, four success criteria, DECISIONS.md, 20 evaluation cases (accepted) |
| 2 | This SoW, architecture, pricing, risk register, system contracts, synthetic data shapes, cloud account provisioned |
| 3 | Working pipeline: LangGraph agents, container, retrieval with citations, LangSmith tracing, CI gate, all four outcomes produced; model accuracy measured and `gpt-4o-mini` confirmed or replaced |
| 4 | Data access boundary, authorization on every route, two-user access test, audit trail |
| 5 | 150-case evaluation suite (also loaded as a LangSmith dataset), dashboard with alarm, incident drill, runbook, client demo, handover pack |

## 4. Acceptance criteria
The system is accepted when a first-time user, working only from the deployed system and its documentation, can demonstrate each of the following:
1. **Decision on any claim.** Any claim in the corpus returns a first decision, reasoning and cited evidence.
2. **Refusal on entitlement.** A request from a user not entitled to a claim returns no claim data, and the refusal appears in the audit trail.
3. **Attribution.** Model judgment is distinguishable from deterministic computation in every response.
4. **Reproducible evidence.** The evaluation suite runs on the submitted commit and reports its results.
5. **Operability without the author.** The system is run from the runbook, observed on the dashboard, and recovered after an induced failure.

Measured targets (from the success criteria): decision accuracy ≥ 90%, p95 latency ≤ 60 s, adjuster confirmation ≥ 85%, fraud routing recall ≥ 90% with ≤ 5% false routes, on the 150-case suite. Failing the evaluation gate blocks release.

## 5. Intellectual property
- **Client owns** its data, policy documents, claim fixtures and the evaluation cases built from them.
- **Provider owns** pre-existing tools and know-how, and grants the client a perpetual, non-exclusive licence to use them as embedded in the deliverables.
- **Deliverables** (code, prompts, configuration, documentation) are assigned to the client on payment in full, excluding third-party and open-source components under their own licences.
- Prompts and evaluation sets are part of the deliverables.

## 6. Data handling
- **Synthetic data only.** No production or personally identifiable data is introduced at any stage. Real data requires a written change order and a separate data protection review.
- **Isolation:** the service runs in a client-designated AWS account and region; data stays in that region, except prompts sent to the OpenAI API and traces sent to LangSmith, which carry synthetic data only.
- **Third-party model:** only synthetic claim text and policy clauses are sent to the OpenAI API (chat and embeddings), and LangSmith traces contain full prompts and claim text. Before any real data use, the provider confirms the OpenAI API's and LangSmith's no-training-on-customer-data terms and either self-hosts LangSmith or masks inputs before tracing. OpenAI lists `gpt-4o-mini` as deprecated, so the provider confirms availability in Week 3 and names a fallback OpenAI model.
- **Access:** least privilege; every call to a client system is audit-logged with user, action, resource and outcome; logs retained 12 months.
- **Secrets** (OpenAI and LangSmith keys, database credentials, token signing key) are held in AWS Secrets Manager, never in code or prompts.
- **Deletion:** synthetic data and the AWS environment are removed within 30 days of handover on request.

## 7. Client responsibilities
Name an approver and an adjuster reviewer; provide system access or fixtures for the three systems, the policy clause corpus, and gold labels for evaluation cases within agreed dates; attend the weekly review.

## 8. Timeline and checkpoints
Week 1 Discovery → Week 2 Design and SoW → Week 3 Build → Week 4 Integrate and guard → Week 5 Prove and hand over. Checkpoint review end of week 2; final acceptance review end of week 5.

## 9. Change control
Changes to scope, schedule or fee require a written change request, impact assessment and approver sign-off. Work outside scope does not start without it.

## 10. Fees and assumptions
Fixed fee for the five-week build plus pass-through cloud, OpenAI and LangSmith costs, as detailed with all assumptions in the pricing model. Fee assumptions are part of this SoW.

**Signatures:** Client approver ______________ Date ______ · Provider ______________ Date ______
