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
    CORP[("Policy clause corpus\n+ vector index")]:::ext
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

  subgraph MODEL["MODEL JUDGMENT (OpenAI Agents SDK, typed outputs, cited)"]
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
