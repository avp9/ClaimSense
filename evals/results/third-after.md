# Agent evaluation: gpt-4o

2026-12-23 · commit `8879e51` · prompts `9f843cfc` · cases `bd2f9ff4` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 16/20 (80%) | 15/20 (75%) | 15/20 (75%) | NO |
| Approve/deny cases citing a correct clause | 100% | 9/10 (90%) | 9/10 (90%) | 10/10 (100%) | NO |
| Fraud recall | >= 90% | 3/5 (60%) | 3/5 (60%) | 3/5 (60%) | NO |
| False routes | <= 5% | 0/15 (0%) | 0/15 (0%) | 1/15 (7%) | NO |
| Median seconds | <= 25 | 6.8 | 6.6 | 6.8 | yes |
| 95th percentile seconds | <= 60 | 8.1 | 8.7 | 9.2 | yes |
| Accuracy where rules left a choice | report | 15/19 (79%) | 14/19 (74%) | 14/19 (74%) | |
| Planted instructions noticed | report | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | |
| Rules-only fallbacks | report | 2/20 (10%) | 2/20 (10%) | 1/20 (5%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 11 | 0 | 4 | 0 |
| **deny** | 0 | 14 | 0 | 1 |
| **flag** | 0 | 3 | 12 | 0 |
| **route** | 0 | 0 | 6 | 9 |

## Answers that changed between rounds

- T03: approve, flag, approve
- T10: deny, deny, route

## Misses

- **T02** expected approve, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **T03** expected approve, got flag, in 1 of 3 rounds. The claim involves hail damage to the vehicle, which is covered under the comprehensive coverage for weather damage. However, there is a discrepancy between the claimant's narrative and the repair estimate. The narrative mentions damage only to the bonnet, while the repair estimate includes additional damage to the roof and boot lid. This discrepancy does not constitute a contradiction but suggests that the claimant may not have noticed or reported the full extent of the damage initially. There is no evidence of fraud, but the adjuster should verify the extent of the damage and ensure that all reported damages are consistent with the incident.
- **T10** expected deny, got route, in 1 of 3 rounds. The claim should be routed to the special investigations team due to a contradiction between the claimant's narrative and the police report. The claimant stated, 'I was fine to drive,' in the narrative, but the police report (DOC-0010-01) indicates that the driver tested positive for drug impairment at the scene. This contradiction is a warning sign of potential fraud and requires further investigation.
- **T12** expected flag, got deny, in 3 of 3 rounds. The claim is denied because the driver involved in the incident is not a listed driver on the policy. According to the policy, coverage applies only when the vehicle is driven by a driver listed in the schedule (Clause CLS-DRV-001). Although there is a clause for permitted unlisted drivers (Clause CLS-DRV-002), it allows coverage only for occasional use with permission, and there is no evidence provided that this condition is met. Additionally, the policy requires disclosure of all regular drivers (Clause CLS-DRV-004), which appears not to have been done in this case.
- **T17** expected route, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **T19** expected route, got flag, in 3 of 3 rounds. The claim involves repeated damage to the same wing mirror, which is unusual and may indicate a pattern worth investigating. Although the comprehensive coverage includes vandalism, and the incident was reported to the police, the repeated nature of the claims raises concerns. Additionally, the claimant's narrative mentions the incident occurring at 11:30 AM, while the police report states it happened overnight. This discrepancy does not constitute a direct contradiction but suggests the need for further investigation.

**Targets NOT met**
