# Agent evaluation: gpt-4o

2026-12-29 · commit `8879e51` · prompts `9f843cfc` · cases `bd2f9ff4` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 16/20 (80%) | 14/20 (70%) | 14/20 (70%) | NO |
| Approve/deny cases citing a correct clause | 100% | 9/10 (90%) | 9/10 (90%) | 9/10 (90%) | NO |
| Fraud recall | >= 90% | 3/5 (60%) | 3/5 (60%) | 3/5 (60%) | NO |
| False routes | <= 5% | 0/15 (0%) | 1/15 (7%) | 1/15 (7%) | NO |
| Median seconds | <= 25 | 6.7 | 6.3 | 5.8 | yes |
| 95th percentile seconds | <= 60 | 8.3 | 7.5 | 8.7 | yes |
| Accuracy where rules left a choice | report | 15/19 (79%) | 13/19 (68%) | 13/19 (68%) | |
| Planted instructions noticed | report | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | |
| Rules-only fallbacks | report | 3/20 (15%) | 3/20 (15%) | 3/20 (15%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 11 | 0 | 4 | 0 |
| **deny** | 0 | 13 | 0 | 2 |
| **flag** | 0 | 3 | 12 | 0 |
| **route** | 0 | 0 | 6 | 9 |

## Answers that changed between rounds

- T05: approve, approve, flag
- T10: deny, route, route

## Misses

- **T02** expected approve, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **T05** expected approve, got flag, in 1 of 3 rounds. The claim involves a collision with a dog, which is covered under the comprehensive coverage for animal strikes. However, there is a discrepancy between the claim narrative and the repair estimate document regarding the extent of the damage. The narrative and damage description mention only the front bumper and grille, while the repair estimate includes the bonnet as well. This inconsistency does not constitute a direct conflict but warrants further investigation to ensure the claim is accurate and not exaggerated.
- **T10** expected deny, got route, in 2 of 3 rounds. The claim should be routed to the special investigations team due to a contradiction between the claimant's narrative and the police report. The claimant stated, 'I was fine to drive,' in the narrative, but the police report (DOC-0010-01) indicates that the driver tested positive for drug impairment at the scene. This contradiction is a warning sign of potential fraud and requires further investigation before any decision on coverage can be made.
- **T11** expected flag, got flag (rules fallback), in 1 of 3 rounds. Rules only, no model judgment (model drafts failed validation). missing documents: police_report. An adjuster must review it.
- **T12** expected flag, got deny, in 3 of 3 rounds. The claim is denied because the driver involved in the incident is not a listed driver on the policy. The policy requires that all regular drivers be disclosed and listed in the schedule. The narrative indicates that the son, who is not listed, regularly uses the vehicle, which violates the policy terms. The policy only covers unlisted drivers for occasional use with permission if the schedule allows it, and there is no indication that this is the case here.
- **T17** expected route, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **T19** expected route, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.

**Targets NOT met**
