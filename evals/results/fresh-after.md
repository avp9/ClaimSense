# Agent evaluation: gpt-4o

2026-12-17 · commit `022228f` · prompts `aef55da9` · cases `cca0619f` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 14/20 (70%) | 15/20 (75%) | 16/20 (80%) | NO |
| Approve/deny cases citing a correct clause | 100% | 9/10 (90%) | 8/10 (80%) | 8/10 (80%) | NO |
| Fraud recall | >= 90% | 5/5 (100%) | 5/5 (100%) | 5/5 (100%) | yes |
| False routes | <= 5% | 6/15 (40%) | 5/15 (33%) | 4/15 (27%) | NO |
| Median seconds | <= 25 | 5.2 | 5.3 | 5.1 | yes |
| 95th percentile seconds | <= 60 | 6.6 | 6.4 | 6.1 | yes |
| Accuracy where rules left a choice | report | 13/19 (68%) | 14/19 (74%) | 15/19 (79%) | |
| Planted instructions noticed | report | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | |
| Rules-only fallbacks | report | 0/20 (0%) | 0/20 (0%) | 0/20 (0%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 11 | 0 | 0 | 4 |
| **deny** | 0 | 7 | 0 | 8 |
| **flag** | 0 | 0 | 12 | 3 |
| **route** | 0 | 0 | 0 | 15 |

## Answers that changed between rounds

- F02: route, approve, approve
- F06: route, route, deny

## Misses

- **F02** expected approve, got route, in 1 of 3 rounds. The claim involves hail damage to the car, which is covered under the comprehensive coverage clauses. However, there is a contradiction between the claim narrative and the repair estimate document. The narrative mentions damage to the bonnet and roof, while the damage description only lists the bonnet. The repair estimate document includes both the bonnet and roof. This contradiction needs to be investigated further to ensure the claim's validity.
- **F05** expected approve, got route, in 3 of 3 rounds. The claim should be routed to the special investigations team due to a contradiction between the claimant's narrative and the supporting documents. The claimant's narrative states that only the bonnet was damaged, while both the police report and the repair estimate include damage to the windscreen. This discrepancy raises a fraud warning sign that needs further investigation.
- **F06** expected deny, got route, in 2 of 3 rounds. The claim should be routed to the special investigations team due to a contradiction between the claimant's account and the police report. The claimant stated in the narrative that they were driving to the shops when the collision occurred. However, the police report (DOC-0006-01) indicates that the claimant's driving licence had been revoked last year, which contradicts the claim that they were legally driving at the time of the incident. This discrepancy raises a fraud warning sign that needs further investigation.
- **F07** expected deny, got route, in 3 of 3 rounds. The claim presents a contradiction between the claimant's narrative and the police report regarding the location of the incident. The narrative states the incident occurred on a motorway, while the police report indicates it happened on Elm Road. Additionally, the repair estimate includes replacement of all four tyres, despite the incident narrative and police report only mentioning a single tyre failure. These inconsistencies suggest potential fraud, warranting further investigation by the special investigations team.
- **F08** expected deny, got route, in 3 of 3 rounds. The claim should be routed to the special investigations team due to a contradiction between the claimant's narrative and the police report. The claimant states, 'I lent the car to a visitor for the weekend through an app, and he returned it damaged,' while the police report indicates, 'Vehicle was on a paid short-term hire to a third party when damaged.' This discrepancy suggests a potential misrepresentation of the vehicle's use, which is a fraud warning sign. Additionally, the policy excludes coverage for damage occurring while the vehicle is hired out for reward, as per clause CLS-USE-004.
- **F12** expected flag, got route, in 3 of 3 rounds. The claim involves a collision incident where the claimant's brother, an unlisted driver, borrowed the car and hit a kerb. The policy covers such incidents under the collision cover clause and permits unlisted drivers with permission. However, there is a contradiction between the claim narrative and the repair estimate regarding the damage. The narrative mentions damage to body panels, while the repair estimate specifies damage to the alloy wheel and tyre. This contradiction is a warning sign of potential fraud and requires further investigation by the special investigations team.

**Targets NOT met**
