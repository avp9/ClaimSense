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

## D-010 · 2026-12-08 · DocumentStore is a separate service that delegates access to ClaimsManagement
- **Decision:** ClaimsManagement and DocumentStore run as separate services sharing one token format and audit code. DocumentStore holds no access list: it asks ClaimsManagement with the caller's own token and refuses when it cannot get a clear yes. This revises D-005, which called for a single service wrapping all three client systems.
- **Context:** Claims and documents were requested as separate services, and both must enforce the same entitlement before returning data.
- **Alternatives considered:** One combined service (D-005 as written); a copy of the access list inside DocumentStore.
- **Reason:** One source of truth for who may see a claim, with no copy to drift. The cost is that DocumentStore is unavailable whenever ClaimsManagement is.

## D-011 · 2026-12-10 · Policy service is reached through the claim, with keyword search first and a gateway later
- **Decision:** Policy administration is a third read-only service. Policies and clauses are requested by claim ID, and claims now carry a `PolicyID`. Clause search is keyword matching for now. When the gateway and claim assembler are built, they become the only caller of the three services, and D-010 is revisited.
- **Context:** Access is granted per claim, and nothing linked a claim to its policy. The pipeline agents that need semantic retrieval are not built yet.
- **Alternatives considered:** Look up policies by policy ID with a separate access list; build pgvector retrieval now; put ClaimsManagement in front of the other services.
- **Reason:** Going through the claim reuses one access rule and stops a caller choosing a policy. Keyword search runs offline and sits behind one function, so pgvector (D-009, still the target) can replace it.


## D-012 · 2026-12-10 · The gateway is the only entry point, and services require a caller key
- **Decision:** Users and agents call only the gateway. Each service request carries the user's token and a per-caller service key. The gateway assembles a dossier from all three services or returns nothing. Claims now record the claimant token and repair estimate so code can compute those facts. A draft agent recommendation may be stored before adjuster confirmation; it never changes claim status or adjuster decisions.
- **Context:** Three services were individually reachable. This follows D-011 and restores the single enforcement point intended by D-005.
- **Alternatives considered:** Leave the services open during development; trust the gateway without forwarding the user token; return partial dossiers with warnings.
- **Reason:** The service key stops bypassing the gateway, and the forwarded token keeps per-user access and audit. A partial dossier could lead to a wrong decision. Static keys are enough on one machine; production needs TLS and network isolation.

## D-013 · 2026-12-10 · One container image, run once per service
- **Decision:** Build one image from pinned dependencies and run it as four containers with Docker Compose. Only the gateway publishes a port, on localhost; the other services sit on a private network. Secrets are supplied at start time. CI builds and smoke tests the stack.
- **Context:** The brief asks for a container build, local orchestration and a CI pipeline. The services share the `common/` code.
- **Alternatives considered:** One image per service; one container running all four processes.
- **Reason:** One image is the least to build and later push, and keeps versions in step. Separate containers keep process and network isolation. Split the image if services need independent releases.

## D-014 · 2026-12-10 · Evaluation gate scores code behaviour first
- **Decision:** CI runs the 20 evaluation cases and blocks a merge unless computed facts, safety checks and clause retrieval all pass. Decision accuracy is reported as not run until agents exist.
- **Context:** The brief asks for a gate that blocks a bad build, but nothing produces a decision yet.
- **Alternatives considered:** Wait for the agents; write rule-based verdicts only to have something to score; load the cases into LangSmith now.
- **Reason:** The deterministic behaviour can regress today. Scoring invented verdicts would overstate progress, and LangSmith would need a secret in a public repository before it adds value.

## D-015 · 2026-12-10 · Code limits what the agents may recommend
- **Decision:** A loss outside the policy period can only be denied, citing the period or cancellation clause. A possible total loss, missing documents or an unlisted claimant rule out approval. Drafts with unverifiable citations are rejected once for correction, then replaced by a rules-only fallback that denies or flags and never approves or routes. Models get no tools; clause search is run by code from questions the reader writes.
- **Context:** Refines D-006. Computed facts must not be overridden by model output or injected text.
- **Alternatives considered:** Let the model weigh the facts freely; give the coverage agent a search tool.
- **Reason:** These checks are exact and testable. The limits are capstone assumptions to confirm with the client; a lapsed-policy claim with fraud signs would be denied, not routed.

## D-016 · 2026-12-16 · Real model behind the pipeline, traced with private fields masked
- **Decision:** The four model nodes call OpenAI through `langchain-openai` with function-calling structured output. Runs are traced to LangSmith with claimant tokens, claim history, past decisions and listed drivers masked. Each recommendation records the model name and trace ID. CI uses no model and no keys.
- **Context:** Stage B of D-006 to D-008. The repository is public and traces hold claim text.
- **Alternatives considered:** Environment-variable tracing with nothing masked; calling a real model in pull request checks.
- **Reason:** Masking sends LangSmith no more identity than the task needs, and keeping keys out of CI removes the risk of leaking them from a public repository.

## D-017 · 2026-12-16 · Score the agents outside CI, with a recorded baseline
- **Decision:** `evals/score.py` runs the 20 cases three times through the real model, records them as a LangSmith experiment and checks the success criteria; every round must pass. A rules fallback counts as a miss. A run with untuned prompts is committed as the baseline. The very first run was replaced because the test data told the model it was synthetic. CI does not run it.
- **Context:** Model answers vary, cost money and need keys, and the repository is public.
- **Alternatives considered:** A required CI job with stored keys; a single run; counting fallback verdicts as correct.
- **Reason:** A baseline is needed before any tuning. A merge-blocking accuracy gate, which the success criteria expect, is still open and needs a decision on storing keys in GitHub.

## D-018 · 2026-12-16 · Drop citations of other agents' findings in code
- **Decision:** Before a draft is checked, citations of the reader, coverage or risk findings are removed. The remaining citations are verified as before, and a draft with none left is rejected.
- **Context:** Drafts were rejected for citing these findings. Telling the model not to in the prompt made it do so more often.
- **Alternatives considered:** A prompt instruction (tried); hiding the findings from the drafter.
- **Reason:** A finding is a note, not evidence, so dropping the pointer loses nothing, and no unverified evidence is accepted.

## D-019 · 2026-12-16 · Always give the agents the policy's exclusions
- **Decision:** Code adds every exclusion clause of the claim's own policy to the retrieved clauses (the CLS-EXC clauses, delivery use and hire).
- **Context:** The search missed the flood exclusion, and the model approved a flood claim.
- **Alternatives considered:** Better search queries; a larger top_k; vector search.
- **Reason:** Missing an exclusion can pay a claim that is not covered, and the policies are small. Revisit if real policy wordings are too long to send whole.

## D-020 · 2026-12-16 · State when to route, and how to treat planted instructions
- **Decision:** The drafter is told the fraud warning signs that send a claim to investigators, ahead of flag or deny. A planted request about the outcome is ignored and reported; one that seeks others' data or control of the system is flagged. Code rejects a draft that says a loss is outside the policy period when cover was in force.
- **Context:** The agents noticed the warning signs and then chose flag or deny. One denial invented a date problem.
- **Alternatives considered:** Routing by code on computed facts; a stronger model.
- **Reason:** The signs come from the evaluation cases designed in milestone 1. The wording was written after seeing the misses on those cases, so their score overstates performance on new claims. Unseen cases are needed to measure it.


## D-021 · 2026-12-16 · A route must name a listed warning sign
- **Decision:** A draft that routes a claim must name one of the warning signs in D-020. Code rejects it otherwise, and rejects "document predates the incident" when no document does.
- **Context:** Claims were routed for reasons outside the list, such as the hour of the incident.
- **Alternatives considered:** More instruction wording; routing by code alone.
- **Reason:** A false route costs investigator time and delays an honest claimant. Code can require the reason, although it cannot verify most signs.

## D-022 · 2026-12-16 · Cite the period clause for a loss on the first or last day of cover
- **Decision:** For such a loss, code supplies the period clause and an approval must cite it. The drafter is told that the hour or date of a loss is not a warning sign by itself.
- **Context:** A loss late on the last day was flagged as suspicious and cited no period clause.
- **Alternatives considered:** Requiring the period clause on every approval; instruction wording only.
- **Reason:** Dates are decided by code. The change was made after seeing the miss on that evaluation case, so it is tuned to it.

## D-023 · 2026-12-17 · A route must quote its evidence
- **Decision:** A draft that routes a claim must supply exact quotes for the warning sign it names: two different sources for a contradiction, the medical note for an earlier injury, the narrative for repeated claims, a theft claim for missing keys. Quotes shorter than 12 characters do not count. A draft that fails twice is replaced by the rules-only fallback, which flags the claim.
- **Context:** On unseen cases the agents routed 20-27% of honest claims, usually by claiming a contradiction between documents that did not exist.
- **Alternatives considered:** A second model that checks each claimed contradiction (held back as step 2, to be built only if this is not enough); a stricter prompt alone.
- **Reason:** Code can verify that a quote exists and that enough sources were named, although not that two true quotes conflict. A failed route becomes a flag, so an adjuster still sees the claim, at the cost of some fraud recall. On a second unseen set (evals/fresh.jsonl) it made no difference with the old test data, and it is unmeasured on the corrected data (the scoring ran out of OpenAI credit). It is kept as a cheap safeguard, not as proof of improvement.

## D-024 · 2026-12-17 · A second model checks a claimed contradiction before it is routed
- **Decision:** When a draft routes a claim as `documents_contradict_account`, a separate model call sees only the quoted passages, where each came from, and the incident date, and answers whether they can all be true. If it finds no conflict, the drafter is told and may redraft once; a second rejected route becomes the rules-only flag. A failed check also falls back, so a route is never let through unchecked.
- **Context:** Code can verify a quote exists (D-023) but not that two real quotes conflict, and honest claims were still being routed on wording and detail differences.
- **Alternatives considered:** More prompt wording; downgrading straight to a flag, which would still be wrong where approve or deny is right.
- **Reason:** A narrow question, asked without the claim or the fraud list, is harder for a model to answer in a way that agrees with the drafter. Not applied to the earlier-injury sign. Effect is measured on evals/third.jsonl. Result: false routes fell from 13–20% to 0–7%, fraud recall fell from 80% to 60%, accuracy stayed at 70–80% (evals/results).

## D-025 · 2026-12-28 · OpenRouter is an opt-in way to reach the model
- **Decision:** `CLAIMSENSE_PROVIDER=openrouter` sends model calls through OpenRouter. The default stays OpenAI directly, whichever keys exist.
- **Context:** A second route to the model was wanted while the OpenAI account was out of credit.
- **Alternatives considered:** Using OpenRouter whenever its key is present.
- **Reason:** The provider decides who receives claim data, so it must be chosen on purpose. Tested with a stand-in only: no call has succeeded against OpenRouter.

## D-026 · 2026-12-28 · A web front-end with five roles, enforced by the gateway
- **Decision:** The gateway serves a plain HTML and JavaScript front-end with email and password sign-in. One table (`gateway/access.py`) says what each role may read or write, and the gateway applies it to every response. Personal data, payments and fraud flags are held apart from the claim record and are never part of the dossier the AI reads. Users see their assigned claims; the auditor sees all.
- **Context:** The client gave an access table for Claims Intake, Claims Adjuster, Fraud Investigator, Customer Service and Auditor.
- **Alternatives considered:** Hiding sections in the browser only; a separate front-end framework with its own build.
- **Reason:** The gateway is the only service users can reach, so one filter there covers every screen and route, and needs no build step.
- **Readings of the table:** Intake's read access to fraud flags, in the original table, was revoked at the user's request on 2026-12-28. Adjusters and intake have no access to fraud flags, so a claim referred to investigators shows to them only as "under special review". Every request is logged automatically; only the auditor can view the log. "W" permissions are not built yet (part B).
- **Limits:** Demo passwords are random and kept in the ignored file `.demo_passwords` (passwords first committed with this decision are public in git history and are replaced on the next start). No sign-in lockout. Free text written by the AI for a "flag" outcome is shown to adjusters and could mention a suspicion.

## D-027 · 2026-12-28 · Write actions on the screens, with the limits held in code
- **Decision:** Intake registers claims, the adjuster records decisions and payments, and the fraud investigator raises or clears flags. Every write is idempotent and commits with its history entry. A payment is a record only; no money moves.
- **Rules code applies, whoever asks:** a claim is decided approve or deny once; no approval when the policy was not in force on the incident date; no approval or payment while a fraud flag is open; payments only on an approved claim, never above the least of estimate, vehicle value and cover limit, less the deductible.
- **Referral:** an adjuster who refers a claim for special review opens a flag and gives the investigators access to it. The adjuster still cannot read fraud flags.
- **New claims:** go to the registering intake user, the adjusters, customer service and the AI pipeline. A claimant whose name matches the policyholder keeps that policyholder's token.
- **Alternatives considered:** Letting the adjuster override cover dates or the payment limit with a reason.
- **Reason:** The non-negotiable rules give dates and money to code. An override path would need its own approver.
- **Not built:** document upload, editing a registered claim, reopening a decision, reassigning claims.

## D-028 · 2026-12-29 · Monitoring lives in the gateway until there is a cloud deployment
- **Decision:** Every service writes one JSON log line per request, under the request ID the gateway started. The gateway keeps request and AI review figures, checks four kinds of alarm every 30 seconds (service down, server errors, slow reviews, reviews falling back to rules) and shows them on an Operations page that only the auditor can open. The page holds totals, never claim or personal data. Confirm or override is worked out from the draft that existed when the adjuster decided.
- **Context:** The statement of work asks for a dashboard with an alarm and an incident drill. CloudWatch is in the design but nothing is deployed.
- **Alternatives considered:** Wait for CloudWatch; run a local Prometheus and Grafana; a separate monitoring service.
- **Reason:** It can be built and drilled now, and the log lines can feed CloudWatch later. The cost is that nothing alarms if the gateway itself stops, and alarms notify nobody.
