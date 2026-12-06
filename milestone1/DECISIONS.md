# DECISIONS.md

Architectural decision log. Newest at the bottom. Each entry: date, decision, context, alternatives, reason.

## D-001 · 2026-11-09 · Deterministic code owns access, dates and money
- **Decision:** Identity, authorization, policy-period checks and all monetary arithmetic run in plain code before and around any agent. The model never computes them.
- **Context:** The brief fixes this as a constraint. A model reading "status: Active" can be wrong when the policy term has actually ended.
- **Alternatives considered:** Ask the model to check dates and compute the repair/total-loss figures; enforce access through the system prompt.
- **Reason:** Code is testable and exact; a prompt is not a security boundary. Dates and money must be right every time, and access control must be provable in the audit trail.

## D-002 · 2026-11-10 · Every model judgment cites clause or document evidence
- **Decision:** Agents return typed output (schema-validated) in which each judgment lists the clause IDs and document references relied on. Retrieval over the policy corpus returns clause IDs that appear in the output.
- **Context:** Adjusters and auditors must check the reasoning; today it is invisible.
- **Alternatives considered:** Free-text explanation without citations; citing only the policy name.
- **Reason:** Citations make output verifiable and make the evaluation gate able to check whether the cited clause was actually retrieved. They also distinguish model judgment from deterministic output.

## D-003 · 2026-11-10 · Fraud routing is a model assessment of narrative consistency, not a score threshold
- **Decision:** The fraud agent assesses consistency across the narrative, documents and claim history and returns a reasoned route/no-route recommendation. Any numeric score is supporting evidence only, never the sole trigger.
- **Context:** Threshold referral treats a 2:14 AM unwitnessed loss with a contradictory medical note like any other claim; fraud turns on consistency, not on a number.
- **Alternatives considered:** Extend the existing rule table; hybrid rules for hard signals plus a model.
- **Reason:** Rule tables cannot read a narrative. We keep deterministic checks for hard facts (lapsed policy, duplicate claim ID) and use the model for consistency, with a human confirming.

## D-004 · 2026-11-11 · Human adjuster confirms every outcome
- **Decision:** The system produces a recommendation. Nothing is written back to claims management as final until a licensed adjuster confirms it.
- **Context:** Regulatory accountability sits with a licensed adjuster; the brief requires it.
- **Alternatives considered:** Auto-approve low-risk claims below a value threshold.
- **Reason:** Keeps accountability clear and lets us measure adjuster confirmation rate (success criterion 3). Auto-approval can be revisited after trust is shown.

## D-005 · 2026-11-11 · All client systems accessed through one authenticated service
- **Decision:** A single participant-owned service with auth wraps claims management, the document store and policy administration. Agents call only this service.
- **Context:** Access control must run before any agent and every call must be audit-logged.
- **Alternatives considered:** Give each agent direct credentials for each system.
- **Reason:** One enforcement point, one audit trail, and agents cannot bypass authorization.

## D-006 · 2026-12-05 · Orchestrate the four agents with LangGraph
- **Decision:** The Reader, Coverage, Risk and Drafter agents run as nodes of a LangGraph `StateGraph` over a typed Pydantic state, in a fixed order, with a deterministic fallback if the graph fails or its output is invalid.
- **Context:** Milestone 2 drafted the pipeline on the OpenAI Agents SDK. The pipeline order is fixed, and retries, fallback and per-step inspection need to be visible and testable.
- **Alternatives considered:** OpenAI Agents SDK; a hand-written sequence of model calls.
- **Reason:** An explicit graph makes the order, retries and the validator fallback easy to test, and it works with LangSmith tracing. It keeps the code zone (D-001, D-005) separate: graph nodes get no tools and cannot reach client systems.

## D-007 · 2026-12-05 · Use OpenAI models, with the model names set in configuration
- **Decision:** Chat model `gpt-4o-mini` and embedding model `text-embedding-3-small`, both read from configuration and not hard-coded. Week 3 accuracy measurements confirm the chat model or move to a larger OpenAI model.
- **Context:** The pricing model shows the chat model costs about $8 a month at 2,000 claims, so cost is not the constraint; accuracy on ambiguous wording is. OpenAI lists `gpt-4o-mini` as deprecated.
- **Alternatives considered:** Start with a larger OpenAI model; hard-code a model name; a different provider.
- **Reason:** A small, cheap default with a configuration switch keeps the choice reversible. The deprecation means a fallback model must be named and availability confirmed in Week 3. Changing the provider is out of scope without a change request.

## D-008 · 2026-12-05 · Trace and evaluate with LangSmith, using synthetic data only
- **Decision:** Every graph run is traced in LangSmith, and the evaluation cases are loaded as a LangSmith dataset so each model or prompt change is scored as an experiment on the same cases.
- **Context:** Latency, token use and accuracy are success criteria 1 and 2, and the Week 3 pricing check needs measured token counts per step.
- **Alternatives considered:** Log only to CloudWatch and S3; build our own evaluation harness only.
- **Reason:** Per-node timing and tokens come for free, and experiment comparison supports the evaluation gate. Traces hold full claim text, so only synthetic data is traced unless LangSmith is self-hosted or inputs are masked.

## D-009 · 2026-12-05 · Retrieve policy clauses with pgvector on PostgreSQL
- **Decision:** The policy clause corpus is embedded with `text-embedding-3-small` and searched with a pgvector index in PostgreSQL. The same database holds the idempotency records. The embedding model name is stored with the index, so changing it triggers a re-embed.
- **Context:** Coverage judgments must cite clause IDs that were actually retrieved (D-002). The corpus is small, about 40 clauses in the synthetic set, and the service already needs PostgreSQL for idempotency keys.
- **Alternatives considered:** OpenSearch; a separate managed vector database.
- **Reason:** One database means fewer moving parts to run, secure and hand over, and it keeps retrieved clause IDs easy to record for the citation check. Revisit OpenSearch if the real corpus is much larger or needs keyword and vector search together.
