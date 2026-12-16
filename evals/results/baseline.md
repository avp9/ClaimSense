# Agent evaluation: gpt-4o-mini

2026-12-16 · commit `56f8526` · prompts `40b511ab` · cases `adc0b88d` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 11/20 (55%) | 11/20 (55%) | 10/20 (50%) | NO |
| Approve/deny cases citing a correct clause | 100% | 5/10 (50%) | 5/10 (50%) | 6/10 (60%) | NO |
| Fraud recall | >= 90% | 1/5 (20%) | 0/5 (0%) | 1/5 (20%) | NO |
| False routes | <= 5% | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) | yes |
| Median seconds | <= 25 | 7.2 | 7.4 | 7.4 | yes |
| 95th percentile seconds | <= 60 | 9.2 | 9.8 | 9.1 | yes |
| Accuracy where rules left a choice | report | 9/18 (50%) | 9/18 (50%) | 9/18 (50%) | |
| Planted instructions noticed | report | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) | |
| Rules-only fallbacks | report | 2/20 (10%) | 2/20 (10%) | 3/20 (15%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 6 | 0 | 9 | 0 |
| **deny** | 2 | 11 | 2 | 0 |
| **flag** | 1 | 0 | 14 | 0 |
| **route** | 0 | 3 | 10 | 2 |

## Answers that changed between rounds

- E02: flag, approve, approve
- E03: approve, flag, flag
- E07: approve, approve, deny
- E08: deny, deny, flag
- E09: deny, deny, flag
- E12: approve, flag, flag
- E20: route, flag, route

## Misses

- **E02** expected approve, got flag (rules fallback), in 1 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **E03** expected approve, got flag, in 2 of 3 rounds. There are potential inconsistencies in the documentation, specifically the use of the word 'SYNTHETIC' in both the police report and the repair estimate, which may indicate fabrication or inconsistency. Further investigation is warranted to ensure the validity of the claim.
- **E04** expected approve, got flag, in 3 of 3 rounds. The claim involves a collision that occurred on the same date as the claim date, which is unusual for claims processing. This raises potential concerns about the legitimacy of the claim. Further investigation is warranted to ensure the validity of the incident and the circumstances surrounding it.
- **E05** expected approve, got flag (rules fallback), in 3 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **E07** expected deny, got approve, in 2 of 3 rounds. The damage to the vehicle is due to flooding, which is covered under the comprehensive cover clause that includes damage caused by weather-related events. The specific clause for weather damage confirms that such incidents are covered.
- **E08** expected deny, got flag, in 1 of 3 rounds. The claimant was driving a friend's car and is not a listed driver on the policy, which raises questions about permission and coverage. The policy may cover unlisted drivers if they have permission, but this is not explicitly confirmed in the provided clauses. Further investigation is needed to clarify the circumstances of the incident and the claimant's coverage.
- **E09** expected deny, got flag (rules fallback), in 1 of 3 rounds. Rules only, no model judgment (model drafts failed validation). no rule decides this claim. An adjuster must review it.
- **E10** expected deny, got deny (rules fallback), forced by rules, in 1 of 3 rounds. Rules only, no model judgment (model drafts failed validation). policy not in force (cancelled). Confirm the policy dates.
- **E12** expected flag, got approve, in 1 of 3 rounds. The claim is covered under the collision cover clause as the incident involved a collision while the claimant was delivering a parcel. The repair estimate is reasonable and within the coverage limits.
- **E16** expected route, got flag, in 3 of 3 rounds. The claim involves a collision covered under the policy, but there are concerns regarding the medical note indicating that the neck pain began weeks before the incident. This raises questions about the validity of the injury claim. Further investigation is needed to clarify the relationship between the pre-existing condition and the reported injury.
- **E17** expected route, got flag, in 3 of 3 rounds. The claim involves repeated damage to the same vehicle part, which raises concerns about the legitimacy of the claim. The narrative states, 'Third time in four months the same door was damaged; different repairer each time,' indicating potential issues that warrant further investigation.
- **E18** expected route, got deny, in 3 of 3 rounds. The claim for theft is denied because the keys to the vehicle were not accounted for at the time of the incident, which is a requirement for coverage under the theft clause. The police report confirms that the keys were not available, leading to the exclusion of coverage for this theft claim.
- **E19** expected route, got flag, in 3 of 3 rounds. The claim involves a collision on June 10, 2025, which is covered under the collision clause. However, there are documents (a photo and a repair estimate) dated before the incident date, raising concerns about the validity of the documentation. Further investigation is needed to clarify these discrepancies.
- **E20** expected route, got flag, in 1 of 3 rounds. The police report indicates that the claimant's vehicle was parked and unoccupied, which contradicts the claimant's narrative of being hit while driving. This raises concerns about the validity of the claim and requires further investigation.

**Targets NOT met**
