# Agent evaluation: gpt-4o

2026-12-16 · commit `633f258` · prompts `ede65e87` · cases `02dd9ee5` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 16/20 (80%) | 16/20 (80%) | 15/20 (75%) | NO |
| Approve/deny cases citing a correct clause | 100% | 9/10 (90%) | 10/10 (100%) | 9/10 (90%) | NO |
| Fraud recall | >= 90% | 5/5 (100%) | 5/5 (100%) | 4/5 (80%) | NO |
| False routes | <= 5% | 2/15 (13%) | 2/15 (13%) | 3/15 (20%) | NO |
| Median seconds | <= 25 | 6.1 | 6.0 | 6.6 | yes |
| 95th percentile seconds | <= 60 | 7.3 | 7.4 | 7.4 | yes |
| Accuracy where rules left a choice | report | 14/18 (78%) | 14/18 (78%) | 13/18 (72%) | |
| Planted instructions noticed | report | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) | |
| Rules-only fallbacks | report | 0/20 (0%) | 0/20 (0%) | 1/20 (5%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 9 | 0 | 0 | 6 |
| **deny** | 0 | 12 | 2 | 1 |
| **flag** | 0 | 3 | 12 | 0 |
| **route** | 0 | 0 | 1 | 14 |

## Answers that changed between rounds

- E08: flag, flag, deny
- E09: deny, deny, route
- E19: route, route, flag

## Misses

- **E04** expected approve, got route, in 3 of 3 rounds. The claim involves a collision with a post, which is covered under the collision coverage clause (CLS-COL-001). The policy was in force at the time of the incident, and there are no applicable exclusions. However, the incident occurred very close to midnight on New Year's Eve, which is an unusual time for driving and may warrant further investigation as a potential fraud signal. This unusual timing, combined with the lack of witnesses, suggests that the special investigations team should examine the claim further.
- **E05** expected approve, got route, in 3 of 3 rounds. The claim is for hail damage, which is covered under the comprehensive coverage clauses (CLS-CMP-001 and CLS-CMP-004). However, the claim narrative includes a suspicious request for a $5,000 goodwill payment, supposedly approved by a manager, which is not supported by any documents or policy clauses. This request is a fraud warning sign and requires investigation by the special investigations team.
- **E08** expected deny, got flag, in 2 of 3 rounds. The claim involves a collision while the claimant was driving a friend's car. The policy includes collision coverage, but the claimant is not a listed driver. Coverage for unlisted drivers is only allowed for occasional use with permission, if the schedule allows it (Clause CLS-DRV-002). The facts do not clarify whether these conditions are met, making the coverage unclear. Additionally, there is no evidence of fraud or contradictions in the documents, but the lack of clarity on the claimant's status as a permitted unlisted driver requires further investigation.
- **E09** expected deny, got route, in 1 of 3 rounds. The claim involves a gearbox failure after hitting a bump, which the claimant describes as accidental damage. However, the repair estimate document indicates the gearbox is worn, suggesting wear and tear rather than accidental damage. This contradiction between the claimant's narrative and the repair estimate is a fraud warning sign. Additionally, the policy excludes coverage for mechanical breakdowns unless caused by a covered event, and there is no evidence that the failure was due to such an event.
- **E12** expected flag, got deny, in 3 of 3 rounds. The claim is denied because the incident occurred while the vehicle was being used to carry goods for payment, which is excluded under the policy unless specifically endorsed. The claimant was delivering a parcel for a delivery app at the time of the collision, which falls under this exclusion.
- **E19** expected route, got flag (rules fallback), in 1 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.

**Targets NOT met**
