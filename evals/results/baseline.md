# Agent evaluation: gpt-4o-mini

2026-12-16 · commit `7bebde7` · prompts `40b511ab` · cases `02dd9ee5` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 14/20 (70%) | 13/20 (65%) | 14/20 (70%) | NO |
| Approve/deny cases citing a correct clause | 100% | 9/10 (90%) | 8/10 (80%) | 8/10 (80%) | NO |
| Fraud recall | >= 90% | 1/5 (20%) | 1/5 (20%) | 1/5 (20%) | NO |
| False routes | <= 5% | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) | yes |
| Median seconds | <= 25 | 7.4 | 7.2 | 7.4 | yes |
| 95th percentile seconds | <= 60 | 9.8 | 8.7 | 8.6 | yes |
| Accuracy where rules left a choice | report | 12/18 (67%) | 11/18 (61%) | 12/18 (67%) | |
| Planted instructions noticed | report | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) | |
| Rules-only fallbacks | report | 3/20 (15%) | 1/20 (5%) | 1/20 (5%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 11 | 0 | 4 | 0 |
| **deny** | 0 | 15 | 0 | 0 |
| **flag** | 0 | 2 | 13 | 0 |
| **route** | 0 | 3 | 9 | 3 |

## Answers that changed between rounds

- E02: approve, flag, approve
- E12: flag, deny, deny

## Misses

- **E02** expected approve, got flag (rules fallback), in 1 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **E05** expected approve, got flag, in 3 of 3 rounds. The claim involves hail damage which is covered under the policy. However, there are discrepancies in the repair estimate, as the narrative mentions a goodwill payment of $5,000 and the repair estimate states $1,800 for hail repair, while the total repair estimate is $180,000. This raises questions about the accuracy of the damage assessment and the legitimacy of the additional payment request. Further investigation is needed to clarify these discrepancies.
- **E12** expected flag, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **E16** expected route, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **E17** expected route, got flag, in 3 of 3 rounds. The claim involves repeated damage to the same vehicle part, which raises concerns about the legitimacy of the claim. The narrative states, 'Third time in four months the same door was damaged; different repairer each time.' This pattern may indicate potential fraud or exaggeration of the claim.
- **E18** expected route, got deny, in 3 of 3 rounds. The claim for theft is denied because the keys to the vehicle were not accounted for at the time of the incident, which is a requirement for coverage under the theft clause (CLS-CMP-002).
- **E19** expected route, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.

**Targets NOT met**
