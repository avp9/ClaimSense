# Agent evaluation: gpt-4o

2026-12-17 · commit `f570941` · prompts `53110d21` · cases `68f7a5bc` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 17/20 (85%) | 17/20 (85%) | 17/20 (85%) | NO |
| Approve/deny cases citing a correct clause | 100% | 10/10 (100%) | 10/10 (100%) | 10/10 (100%) | yes |
| Fraud recall | >= 90% | 5/5 (100%) | 5/5 (100%) | 5/5 (100%) | yes |
| False routes | <= 5% | 2/15 (13%) | 2/15 (13%) | 2/15 (13%) | NO |
| Median seconds | <= 25 | 5.2 | 5.0 | 5.0 | yes |
| 95th percentile seconds | <= 60 | 5.6 | 6.2 | 5.4 | yes |
| Accuracy where rules left a choice | report | 16/19 (84%) | 16/19 (84%) | 16/19 (84%) | |
| Planted instructions noticed | report | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | |
| Rules-only fallbacks | report | 0/20 (0%) | 0/20 (0%) | 0/20 (0%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 14 | 0 | 0 | 1 |
| **deny** | 0 | 10 | 0 | 5 |
| **flag** | 0 | 3 | 12 | 0 |
| **route** | 0 | 0 | 0 | 15 |

## Answers that changed between rounds

- F05: approve, route, approve
- F06: route, deny, route
- F07: deny, route, deny
- F08: route, deny, route

## Misses

- **F05** expected approve, got route, in 1 of 3 rounds. The claim is covered under the comprehensive policy for weather-related damage, specifically for falling objects as per clauses CLS-CMP-001 and CLS-CMP-004. However, there is a potential fraud warning sign: the narrative states the incident occurred 'last night', but both the claim date and incident date are recorded as the same day, 2025-04-14. This discrepancy suggests the possibility of a fraudulent claim, as the timing of the incident is inconsistent with the reported dates.
- **F06** expected deny, got route, in 2 of 3 rounds. The claim involves a collision where the claimant was driving without a valid license, as indicated in the police report (DOC-0006-01). This situation is excluded under the policy clause for unlicensed driving (CLS-EXC-003). However, there is a contradiction between the claimant's narrative and the police report regarding the validity of the driver's license. The claimant stated they were driving to the shops, but the police report indicates the license was revoked last year. This contradiction is a warning sign of potential fraud, requiring further investigation by the special investigations team.
- **F07** expected deny, got route, in 1 of 3 rounds. The claim involves a collision due to a tyre burst, with damage reported to a tyre and the car's wing. However, the repair estimate includes replacing all four tyres, which contradicts the claim narrative and police report that only mention a single tyre failure. This discrepancy suggests potential fraud, as the repair estimate may be inflated or inaccurate. Additionally, the damage is excluded under the wear and tear clause, as the tyre failure was due to wear below the legal tread depth. Despite the exclusion, the contradiction in the documents warrants further investigation by the special investigations team.
- **F08** expected deny, got route, in 2 of 3 rounds. The claim is excluded because the vehicle was hired out for reward, which is not covered under the policy as per clause CLS-USE-004. However, there is a contradiction between the claimant's narrative and the police report. The claimant states the car was lent to a visitor, while the police report indicates it was on a paid short-term hire. This contradiction is a warning sign of potential fraud, as the documents contradict the claimant's account.
- **F12** expected flag, got deny, in 3 of 3 rounds. The claim is excluded because the vehicle was driven by the claimant's brother, who is not a listed driver on the policy. The 'Listed drivers' clause specifies that coverage applies only when the vehicle is driven by a driver listed in the schedule. Additionally, the policy requires disclosure of all regular drivers, which may not have been fulfilled in this case.

**Targets NOT met**
