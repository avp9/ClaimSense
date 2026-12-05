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
| Item | Assumption | Monthly |
|---|---|---|
| Model usage | 2,000 claims × [$0.15] per claim (four agent calls, about 15k tokens in, 3k out; **check current model pricing**) | $300 |
| AWS (Fargate, ALB, logs, storage, index) | small deployment | $600 |
| Optional support retainer | business hours, 4 h/month response and tuning | $4,000 |
| **Total with retainer** | | **$4,900** |
| **Total without retainer** | | **$900** |

## 3. Value case (illustrative)
| Input | Value |
|---|---|
| Claims per month | 2,000 |
| Manual first pass today | 90 min at $55/h loaded = $82.50 |
| With co-pilot (conservative) | 45 min review = $41.25 |
| Adoption | 85% (matches confirmation target) |
| **Monthly saving** | 2,000 × 0.85 × $41.25 = **$70,125** |
| Net after run cost (with retainer) | $65,225 |
| **Payback on $47,500 (fee + pass-through)** | about 0.7 months |

Upper bound (45 → 10 min review, 100% adoption): about $146,700/month. Treat the conservative case as the planning number, and note it depends on real adjuster time and cost, which the client must supply.

## 4. Stated assumptions
1. Volume of 2,000 claims/month and a 90-minute baseline are assumed. They must be confirmed in discovery.
2. Scope is exactly the SoW. Extra systems, real data, or a fourth outcome type triggers a change request.
3. Client provides system fixtures, the policy corpus and gold labels on time (Week 2 for corpus, Week 3 for labels). Each week of delay moves the schedule, not the fee, unless more than 2 weeks.
4. Model pricing and token use are estimates; the pricing is re-validated at Week 3 with measured token counts.
5. Contingency covers estimation error and is released to the client if unused.
6. Rates assume a blended offshore/onshore team and exclude taxes.
7. The client's AWS account is used, so hosting is billed to the client.

## 5. Sensitivity
| Change | Effect |
|---|---|
| Tokens per claim doubles | model cost $300 → $600/month |
| Volume 2,000 → 10,000 claims | model $1,500, AWS about $1,500; retainer unchanged |
| Time saved only 15 min per claim | saving about $23,400/month; payback about 2 months |
| Scope adds one system | about +40 hours ($6,000) and +1 week |
