# Pricing Model

All figures are **proposed assumptions** for a class exercise, in USD. Replace the bracketed inputs with your own and the totals follow.

## 1. Build fee (fixed, 5 weeks)
| Role | Hours | Rate | Amount |
|---|---|---|---|
| Forward deployed engineer (lead) | 200 | $150 | $30,000 |
| QA / evaluation engineer | 60 | $120 | $7,200 |
| Engagement and project oversight | 20 | $140 | $2,800 |
| **Labour subtotal** | 280 | | **$40,000** |
| Contingency (15% of labour) | | | $6,000 |
| **Fixed build fee** | | | **$46,000** |

Cloud and model usage during the build is passed through at cost, estimated at **$1,500** (capped; overage needs approval).

**Payment schedule:** 30% at signing ($13,800), 30% at the Week 2 checkpoint ($13,800), 40% at final acceptance ($18,400).

## 2. Run cost (after handover, per month)

**Model cost per claim** (four LangGraph nodes, about 15k input and 3k output tokens in total, standard tier, no caching). OpenAI list prices per 1M tokens, checked 6 Dec 2026:

| OpenAI model | Input | Output | Cost per claim | 2,000 claims/month |
|---|---|---|---|---|
| **GPT-4o mini (planning model)** | $0.15 | $0.60 | **$0.004** | **$8** |
| GPT-6 Luna | $0.10 | $0.50 | $0.003 | $6 |
| GPT-6.1 Terra | $1 | $5 | $0.030 | $60 |
| GPT-6.2 Sol | $2 | $10 | $0.060 | $120 |
| GPT-6.2 Astra | $8 | $40 | $0.240 | $480 |

GPT-4o mini is the planning model. The model name is a configuration setting, so it can be changed without code changes, and the Week 3 accuracy measurements confirm it or move to a larger model. OpenAI marks GPT-4o mini as deprecated, so confirm it is still available before relying on it and keep a successor in the configuration. The table replaces the earlier flat $0.15 per claim, which was not tied to a model. GPT-4o mini cached input is $0.075 per 1M tokens; caching is not modelled.

| Item | Assumption | Monthly |
|---|---|---|
| Model usage (OpenAI) | 2,000 claims × $0.004 (GPT-4o mini) | $8 |
| Embeddings (OpenAI `text-embedding-3-small`) | about 1M query tokens/month at $0.02 per 1M; corpus indexed once (about 16k tokens) | under $1 |
| LangSmith Plus | 2 seats × $39; about 2,000 base traces/month, inside the 10,000 included | $78 |
| AWS (Fargate, ALB, logs, storage, index) | small deployment | $600 |
| Optional support retainer | business hours, 4 h/month response and tuning | $4,000 |
| **Total with retainer** | | **$4,686** |
| **Total without retainer** | | **$686** |

## 3. Value case (illustrative)
| Input | Value |
|---|---|
| Claims per month | 2,000 |
| Manual first pass today | 90 min at $55/h loaded = $82.50 |
| With co-pilot (conservative) | 45 min review = $41.25 |
| Adoption | 85% (matches confirmation target) |
| **Monthly saving** | 2,000 × 0.85 × $41.25 = **$70,125** |
| Net after run cost (with retainer) | $65,439 |
| **Payback on $47,500 (fee + pass-through)** | about 0.7 months |

Upper bound (45 → 10 min review, 100% adoption): about $146,700/month. Treat the conservative case as the planning number, and note it depends on real adjuster time and cost, which the client must supply.

## 4. Stated assumptions
1. Volume of 2,000 claims/month and a 90-minute baseline are assumed. They must be confirmed in discovery.
2. Scope is exactly the SoW. Extra systems, real data, or a fourth outcome type triggers a change request.
3. Client provides system fixtures, the policy corpus and gold labels on time (Week 2 for corpus, Week 3 for labels). Each week of delay moves the schedule, not the fee, unless more than 2 weeks.
4. Embedding cost is rounded to zero in the totals. Model pricing and token use are estimates; the pricing is re-validated at Week 3 with measured token counts, which LangSmith records per node.
   OpenAI prices are list prices from its developer pricing page. Sources disagreed on some models, and one promotional price ended 30 Nov 2026, so confirm them before signing. Long-context requests, regional data-residency endpoints (10% uplift) and cached input (cheaper) are not modelled.
   LangSmith figures are Plus plan list prices ($39 per seat per month, 10,000 base traces included). One claim is one trace; overage rates were not confirmed.
   Evaluation runs are billed to the same OpenAI account: one pass over the 150-case suite costs under $1 at the GPT-4o mini rate.
5. Contingency covers estimation error and is released to the client if unused.
6. Rates assume a blended offshore/onshore team and exclude taxes.
7. The client's AWS account is used, so hosting is billed to the client.

## 5. Sensitivity
| Change | Effect |
|---|---|
| Tokens per claim doubles | model cost $8 → $16/month |
| Model moves from GPT-4o mini to GPT-6.1 Terra | model cost $8 → $60/month |
| Model moves from GPT-4o mini to GPT-6.2 Sol | model cost $8 → $120/month |
| Volume 2,000 → 10,000 claims | model $40, AWS about $1,500, LangSmith at the 10,000-trace allowance (overage possible); retainer unchanged |
| Time saved only 15 min per claim | saving about $23,400/month; payback about 2 months |
| Scope adds one system | about +40 hours ($6,000) and +1 week |
