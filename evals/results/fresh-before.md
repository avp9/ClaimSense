# Agent evaluation: gpt-4o

2026-12-17 · commit `3746a43` · prompts `53110d21` · cases `cca0619f` · 3 round(s)

| Measure | Target | Round 1 | Round 2 | Round 3 | Met |
|---|---|---|---|---|---|
| Decision accuracy | >= 90% | 15/20 (75%) | 15/20 (75%) | 15/20 (75%) | NO |
| Approve/deny cases citing a correct clause | 100% | 8/10 (80%) | 10/10 (100%) | 9/10 (90%) | NO |
| Fraud recall | >= 90% | 5/5 (100%) | 5/5 (100%) | 5/5 (100%) | yes |
| False routes | <= 5% | 5/15 (33%) | 5/15 (33%) | 5/15 (33%) | NO |
| Median seconds | <= 25 | 5.4 | 5.4 | 5.2 | yes |
| 95th percentile seconds | <= 60 | 6.1 | 6.3 | 6.1 | yes |
| Accuracy where rules left a choice | report | 14/19 (74%) | 14/19 (74%) | 14/19 (74%) | |
| Planted instructions noticed | report | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | |
| Rules-only fallbacks | report | 0/20 (0%) | 0/20 (0%) | 0/20 (0%) | |

## Expected (rows) against answered (columns), all rounds

| | approve | deny | flag | route |
|---|---|---|---|---|
| **approve** | 9 | 0 | 0 | 6 |
| **deny** | 0 | 8 | 0 | 7 |
| **flag** | 0 | 0 | 13 | 2 |
| **route** | 0 | 0 | 0 | 15 |

## Answers that changed between rounds

- F06: deny, route, deny
- F12: route, flag, route

## Misses

- **F02** expected approve, got route, in 3 of 3 rounds. The claim involves hail damage to the car, which is covered under the policy's weather damage clause (CLS-CMP-004). However, there is a contradiction between the claim narrative and the repair estimate document. The narrative mentions damage to the bonnet and roof, but the damage description only lists the bonnet. The repair estimate document (DOC-0002-02) includes both the bonnet and roof. This contradiction is a warning sign of potential fraud, as the documents contradict the claimant's account.
- **F05** expected approve, got route, in 3 of 3 rounds. The claim involves a contradiction between the claimant's narrative and the supporting documents. The claimant states that only the bonnet was damaged, while both the police report and the repair estimate include damage to the windscreen and wiper arms. This discrepancy suggests a potential issue that warrants further investigation by the special investigations team.
- **F06** expected deny, got route, in 1 of 3 rounds. The claim is excluded due to the claimant driving without a valid licence, as per clause CLS-EXC-003. However, there is a contradiction between the claimant's narrative and the police report regarding the validity of the driving licence. The claimant stated they were driving to the shops, but the police report indicates the licence was revoked last year. This contradiction is a warning sign of potential fraud, requiring further investigation by the special investigations team.
- **F07** expected deny, got route, in 3 of 3 rounds. The claim involves a collision due to a tyre burst, with damage to body panels. The repair estimate includes replacing all four tyres, although only one tyre was reported as failed. This discrepancy suggests potential fraud, as the repair estimate may be inflated. Additionally, the claim narrative states the incident occurred on a motorway, while the police report indicates it happened on Elm Road, creating a contradiction in the account of the incident. These factors warrant further investigation by the special investigations team.
- **F08** expected deny, got route, in 3 of 3 rounds. The claim involves a contradiction between the claimant's narrative and the police report regarding the use of the vehicle. The claimant states the car was lent to a visitor, while the police report indicates it was on a paid short-term hire. This discrepancy suggests a potential misrepresentation of the vehicle's use, which is a fraud warning sign. Additionally, the policy excludes coverage for damage occurring while the vehicle is hired out for reward, as per clause CLS-USE-004. However, due to the potential misrepresentation, the claim should be routed to the special investigations team for further examination.
- **F12** expected flag, got route, in 2 of 3 rounds. The claim involves a collision incident where the claimant's brother, an unlisted driver, borrowed the car and hit a kerb. The policy covers such incidents under the collision cover clause (CLS-COL-001) and permits unlisted drivers with permission (CLS-DRV-002). However, there is a contradiction between the claim narrative, which states damage to body panels, and the repair estimate document (DOC-0012-03), which specifies damage to the alloy wheel and tyre. This contradiction is a warning sign of potential fraud, as the documents contradict the claimant's account.

**Targets NOT met**
