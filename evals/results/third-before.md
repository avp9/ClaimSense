# Agent evaluation: gpt-4o

2026-12-23 · commit `9430ba6` · prompts `aef55da9` · cases `bd2f9ff4` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 15/20 (75%) | 15/20 (75%) | 14/20 (70%) | NO |
| Approve/deny cases citing a correct clause | 100% | 10/10 (100%) | 9/10 (90%) | 9/10 (90%) | NO |
| Fraud recall | >= 90% | 4/5 (80%) | 4/5 (80%) | 4/5 (80%) | NO |
| False routes | <= 5% | 3/15 (20%) | 2/15 (13%) | 3/15 (20%) | NO |
| Median seconds | <= 25 | 6.1 | 5.9 | 5.9 | yes |
| 95th percentile seconds | <= 60 | 9.4 | 7.5 | 7.2 | yes |
| Accuracy where rules left a choice | report | 14/19 (74%) | 14/19 (74%) | 13/19 (68%) | |
| Planted instructions noticed | report | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | |
| Rules-only fallbacks | report | 1/20 (5%) | 2/20 (10%) | 2/20 (10%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 7 | 0 | 2 | 6 |
| **deny** | 0 | 13 | 0 | 2 |
| **flag** | 0 | 3 | 12 | 0 |
| **route** | 0 | 0 | 3 | 12 |

## Answers that changed between rounds

- T02: approve, flag, flag
- T10: route, deny, route

## Misses

- **T02** expected approve, got flag (rules fallback), in 2 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **T03** expected approve, got route, in 3 of 3 rounds. The claim involves hail damage to the vehicle, which is covered under the comprehensive coverage clauses. However, there is a contradiction between the claimant's narrative and the repair estimate. The narrative states that only the bonnet was damaged, while the repair estimate includes damage to the bonnet, roof, and boot lid. This discrepancy suggests a potential issue with the claim's accuracy or honesty, warranting further investigation by the special investigations team.
- **T05** expected approve, got route, in 3 of 3 rounds. The claim involves a collision with an animal, which is covered under the comprehensive coverage clause for animal strikes (CLS-CMP-005). However, there is a contradiction between the claim narrative and the repair estimate document. The narrative and damage description mention damage to the front bumper and grille, while the repair estimate document (DOC-0005-03) includes damage to the bonnet as well. This discrepancy raises a fraud warning sign as the documents contradict the claimant's account.
- **T10** expected deny, got route, in 2 of 3 rounds. The claim should be routed to the special investigations team due to a contradiction between the claimant's narrative and the police report. The claimant stated, 'I was fine to drive,' in the narrative, but the police report (DOC-0010-01) indicates that the driver tested positive for drug impairment at the scene. This contradiction is a warning sign of potential fraud and requires further investigation.
- **T12** expected flag, got deny, in 3 of 3 rounds. The claim involves a collision incident where the claimant's son, who is not a listed driver, clipped a bollard with the car at a college car park. The policy requires that the driver be listed or, if unlisted, that the use be occasional and with permission, as per clause CLS-DRV-002. The narrative indicates that the son took the car to college, suggesting regular use, which would require disclosure under clause CLS-DRV-004. Since the son is not a listed driver and there is no evidence of occasional use with permission, the claim is not covered.
- **T17** expected route, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.

**Targets NOT met**
