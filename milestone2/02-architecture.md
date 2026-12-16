# Solution Architecture

**Colour key:** blue = deterministic code · orange = model judgment · green = human · dashed grey = client systems and data (outside our code).
Every arrow carries a flow label (F1–F14), described in the table below the diagram.

![ClaimSense architecture diagram](architecture.svg)

*Image file: [architecture.svg](architecture.svg) (open it in a browser if your Markdown viewer does not show it). The Mermaid version below is the same design as editable source.*

```mermaid
flowchart LR
  ADJ["Adjuster console\n(human)"]:::human

  subgraph CLIENT["Client systems (synthetic fixtures)"]
    direction TB
    CMS[("Claims management")]:::ext
    DOC[("Document store")]:::ext
    POL[("Policy administration")]:::ext
    CORP[("Policy clause corpus\n+ pgvector index\nOpenAI text-embedding-3-small")]:::ext
  end

  subgraph DET["DETERMINISTIC CODE (no model)"]
    direction TB
    GW["API gateway + authN/authZ\nidentity, role, claim entitlement"]:::det
    ASM["Claim assembler\nreads systems, builds dossier"]:::det
    CHK["Rules engine\npolicy-period dates, listed driver,\nmissing documents, repair vs value,\nmoney math, state fault rule"]:::det
    VAL["Output validator\nschema, citations must exist in\nretrieved set, fallback if invalid"]:::det
    AUD["Audit writer\nuser, action, resource, result"]:::det
    FIN["Decision finalizer\nidempotent write after confirmation"]:::det
  end

  subgraph MODEL["MODEL JUDGMENT (LangGraph + OpenAI gpt-4o-mini, typed outputs, cited, traced in LangSmith)"]
    direction TB
    A1["1 Reader\nsummarise file, find contradictions"]:::model
    A2["2 Coverage\nclauses + wording"]:::model
    A3["3 Risk\nfraud narrative consistency,\ninjury, total-loss judgment"]:::model
    A4["4 Drafter\napprove / deny / flag / route\n+ reasoning + citations"]:::model
  end

  ADJ -- "F1 claim request + token" --> GW
  GW -- "F2 authorised request (or refusal)" --> ASM
  GW -. "F3 every decision, granted or denied" .-> AUD
  ASM -- "F4 get claim" --> CMS
  ASM -- "F5 list/get documents" --> DOC
  ASM -- "F6 get policy" --> POL
  ASM -- "F7 dossier" --> CHK
  CHK -- "F8 dossier + computed facts (dates, money, flags)" --> A1
  A2 -- "F9 clause query / top-k clauses" --> CORP
  A1 --> A2 --> A3 --> A4
  A4 -- "F10 typed recommendation" --> VAL
  CHK -- "F11 deterministic fallback verdict" --> VAL
  VAL -- "F12 validated recommendation, produced_by tag" --> ADJ
  ADJ -- "F13 confirm / override" --> FIN
  FIN -- "F14a write decision (idempotency key)" --> CMS
  FIN -- "F14b attach dossier (idempotency key)" --> DOC
  FIN -.-> AUD

  classDef det fill:#e6eef6,stroke:#2b5d8a,color:#10243a;
  classDef model fill:#fbeedd,stroke:#c77a1a,color:#3a2108;
  classDef human fill:#e3f1e8,stroke:#2f7d57,color:#0d2e1d;
  classDef ext fill:#f4f4f4,stroke:#888,stroke-dasharray:4 3,color:#333;
```

## Built so far
| Component in the diagram | Status |
|---|---|
| API gateway, authentication, claim assembler | Built: `gateway/` (port 8000) |
| Claims management, document store, policy administration | Built as separate services (8001-8003) with synthetic data |
| Rules engine | Partly: policy period, listed claimant, repair against value, missing documents. Fallback verdict is in `agents/`. No payout |
| Agents, output validator, fallback | Built in `agents/`: OpenAI model, LangSmith tracing, validator, fallback. Decision accuracy not measured yet |
| Decision finalizer | Not built |
| Clause retrieval | Keyword search; pgvector still planned |

Differences from the diagram: each service writes its own audit log, and an agent may store a
**draft** recommendation before adjuster confirmation. The draft never changes claim status or
adjuster decisions.

## Boundary: what lives where
| Concern | Where | Why |
|---|---|---|
| Identity, tokens, roles, claim entitlement | **Code** (gateway) | A prompt is not a security boundary; runs before any agent |
| Policy-period test, listed-driver test, document completeness | **Code** | Exact, testable; fixes the stale "status: Active" failure |
| Repair vs vehicle value, payout, deductible, any money | **Code** | Models never compute money |
| Jurisdictional fault rule lookup (pure / modified / contributory) | **Code** | Table lookup from the loss state |
| Read the file, spot contradictions | **Model** (Reader) | Needs interpretation |
| Does the clause wording cover this loss? | **Model** (Coverage) | Wording interpretation, cited |
| Fraud narrative consistency, injury severity | **Model** (Risk) | Cross-document judgment |
| Draft recommendation and reasoning | **Model** (Drafter) | Language and synthesis |
| Output schema, citation existence, fallback | **Code** (validator) | Rejects uncited or malformed model output |
| Final decision and write-back | **Human**, then **code** | Adjuster accountable; write is idempotent |

## Data flows
| ID | From → To | Content | Trust / notes |
|---|---|---|---|
| F1 | Adjuster → Gateway | Claim ID, bearer token | Authenticated |
| F2 | Gateway → Assembler | Request + resolved Principal | Refusal returns no claim data |
| F3 | Gateway/Finalizer → Audit | user, action, resource, result | Every call, granted or denied |
| F4 | Assembler → Claims mgmt | GetClaimRequest / Response | Read; etag captured |
| F5 | Assembler → Document store | List/GetDocument | Document text is **untrusted data** |
| F6 | Assembler → Policy admin | GetPolicyRequest / Response | `status_field` may be stale |
| F7 | Assembler → Rules engine | Assembled dossier | In-process |
| F8 | Rules engine → Agents | Dossier + computed facts | Computed facts are authoritative; model may not override |
| F9 | Coverage agent ↔ Corpus | Query, top-k clauses | Retrieved IDs recorded for citation check |
| F10 | Drafter → Validator | `CoPilotRecommendation` | Typed, with citations |
| F11 | Rules engine → Validator | Deterministic fallback verdict | Used if model output invalid or unavailable |
| F12 | Validator → Adjuster | Validated recommendation, `produced_by` | Model vs code distinguishable |
| F13 | Adjuster → Finalizer | Confirm or override | Only path to a write |
| F14a/b | Finalizer → Claims / Doc store | Decision, dossier | Idempotency key; etag precondition |

## Deployment view (AWS)
Container image on ECR → ECS Fargate service behind an ALB (TLS) · Secrets Manager for keys · CloudWatch Logs, metrics, dashboard and alarm · audit logs to an S3 bucket with object lock · OpenSearch or pgvector for the clause index · GitHub Actions CI building and pushing the image only when the evaluation gate passes.

## Tech stack
Items marked **(stated)** come from this document, the contracts or the pricing model. Items marked **(proposed)** are choices made here to fill a gap and need sign-off.

| Layer | Choice | Status | Why |
|---|---|---|---|
| Language | Python 3.11+ | stated (contracts and fixtures are Python) | One language for service, rules, agents and evaluation |
| Contracts and validation | Pydantic v2 (`extra="forbid"`, frozen, money in integer cents) | stated | Same models define client-system calls and model outputs |
| API service | FastAPI on Uvicorn | proposed | Native Pydantic models; gateway dependencies enforce authN/authZ on every route |
| Authentication | Bearer tokens (JWT) verified in the gateway; roles and claim entitlement from the token and a claim-assignment lookup | proposed | Identity is checked in code before any agent runs |
| Rules engine | Plain Python functions, in-process, with unit tests | stated (code, not model) | Dates, money and the fault-rule table must be exact and testable |
| Agent orchestration | LangGraph `StateGraph`: Reader → Coverage → Risk → Drafter as nodes over a typed Pydantic state; structured output on each node | stated | Explicit graph makes the fixed four-step order, retries and the validator fallback visible and testable |
| Model | OpenAI `gpt-4o-mini` via `langchain-openai` (`ChatOpenAI`, structured output); the model name is read from configuration (for example `CLAIMSENSE_MODEL`), so it can change without code changes | proposed | Pricing assumes about 15k tokens in and 3k out per claim; re-validate at Week 3 |
| Embeddings | OpenAI `text-embedding-3-small` via `langchain-openai`, name set in configuration; clauses embedded once at load, one short query embedded per clause search | proposed | Same provider and key as the chat model; about $0.02 per 1M tokens, so cost is negligible. Changing the embedding model means re-embedding the corpus |
| Retrieval | pgvector on PostgreSQL (alternative: OpenSearch) | stated as either/or; pgvector proposed | Clause corpus is small; reuses the one database, so fewer moving parts |
| Application database | PostgreSQL (Amazon RDS) for idempotency keys and stored responses (7-day retention), decision versions and evaluation results | proposed | Needs transactions for same-key replay and conflict checks |
| Audit store | Append-only logs to S3 with object lock, 12-month retention | stated (S3 object lock; retention from the SOW) | Tamper-evident record of every granted and denied call |
| Client-system access | Typed client adapters per system (claims, documents, policy) with synthetic fixtures behind the same interface | stated (fixtures behind contracts) | Build proceeds if client access is delayed (risk R4) |
| Adjuster console | Server-rendered web page (Jinja + HTMX) or a small React app | proposed | Small surface: view recommendation, confirm or override |
| Packaging | Docker image in ECR | stated | |
| Hosting | ECS Fargate behind an ALB with TLS | stated | |
| Secrets | AWS Secrets Manager (model API key, database credentials, token signing key) | stated | No secrets in the image or repo |
| Tracing and evaluation | LangSmith: traces for every graph run (node inputs, outputs, tokens, latency) and the 150-case suite as a LangSmith dataset with experiment comparison | stated | Per-node token and latency data feeds the Week 3 pricing check and the CI gate |
| Observability | CloudWatch Logs, metrics, dashboard and alarm; structured JSON logs carrying a request ID | stated | Supports the operability and incident-drill acceptance criterion |
| CI/CD | GitHub Actions: lint, type-check, unit tests, then the 150-case evaluation gate; image is pushed only if the gate passes | stated | Quality gate blocks regressions in accuracy or latency |
| Testing | pytest for unit and contract tests; an evaluation harness that scores outcome, citation validity and routing recall | proposed | Matches the measured targets in the success criteria |
| Tooling | ruff, mypy, pre-commit | proposed | Cheap consistency checks |

### Decisions still open
1. **OpenAI model and version.** LangGraph does not supply a model; the provider is OpenAI. The default is `gpt-4o-mini` (about $0.004 per claim in the pricing model), configurable. OpenAI lists it as deprecated, so confirm availability and name a fallback model; Week 3 accuracy measurements decide whether a larger model is needed.
2. **pgvector or OpenSearch.** Default to pgvector unless the real corpus is too large or needs hybrid search.
3. **Console technology.** Server-rendered unless the client wants richer interaction.
4. **Identity provider.** Whether tokens come from the client's SSO or are issued by a stub for the build.
5. **Embedding model.** `text-embedding-3-small` is proposed. Confirm its default vector size and availability before creating the pgvector column, and record the model name with the index so a change triggers a re-embed.
6. **Model data terms.** OpenAI's API no-training terms must be confirmed before any real data is used (from the SOW).
7. **LangSmith data handling.** Traces contain full prompts and claim text. Synthetic data only for the build; for real data, use a self-hosted deployment or mask inputs before tracing, and confirm retention terms.
