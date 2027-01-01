# Evaluation runs
Each cell lists the three rounds. Targets: accuracy 90% or more, a correct clause on every approve
and deny, fraud recall 90% or more, false routes 5% or less. **No run meets all of them.**

| Run | Model | Change since the row above | Accuracy | Clause cited | Fraud recall | False routes |
|---|---|---|---|---|---|---|
| [baseline](baseline.md) | gpt-4o-mini | Untuned prompts | 70%, 65%, 70% | 90%, 80%, 80% | 20%, 20%, 20% | 0%, 0%, 0% |
| [after-fixes](after-fixes.md) | gpt-4o-mini | Money in dollars, citation fixes (D-018) | 65%, 65%, 65% | 80%, 80%, 80% | 20%, 20%, 20% | 0%, 0%, 0% |
| [after-exclusions](after-exclusions.md) | gpt-4o-mini | Policy exclusions always supplied (D-019) | 70%, 70%, 65% | 80%, 80%, 80% | 20%, 20%, 20% | 0%, 0%, 0% |
| [after-route](after-route.md) | gpt-4o-mini | Routing and planted-instruction rules (D-020) | 70%, 70%, 75% | 70%, 70%, 70% | 60%, 80%, 80% | 20%, 20%, 7% |
| [gpt-4o](gpt-4o.md) | gpt-4o | Stronger model | 65%, 70%, 60% | 70%, 70%, 70% | 80%, 80%, 80% | 20%, 13%, 20% |
| [gpt-4o-fixed](gpt-4o-fixed.md) | gpt-4o | Two draft-checking bugs fixed | 80%, 80%, 75% | 90%, 100%, 90% | 100%, 100%, 80% | 13%, 13%, 20% |
| [gpt-4o-signs](gpt-4o-signs.md) | gpt-4o | A route must name a warning sign (D-021) | 85%, 90%, 90% | 90%, 80%, 90% | 100%, 100%, 100% | 0%, 0%, 0% |
| [gpt-4o-lastday](gpt-4o-lastday.md) | gpt-4o | Period clause on first or last day (D-022) | 90%, 85%, 90% | 100%, 100%, 90% | 100%, 100%, 100% | 0%, 7%, 0% |

## Unseen cases
Twenty further claims ([holdout.jsonl](../holdout.jsonl)), drafted by Claude and reviewed by the
user, scored once with the final agents. Nothing was changed afterwards to suit them.

| Run | Model | Accuracy | Clause cited | Fraud recall | False routes |
|---|---|---|---|---|---|
| [holdout](holdout.md) | gpt-4o | 75%, 80%, 80% | 100%, 100%, 100% | 100%, 100%, 100% | 27%, 20%, 20% |

The agents catch every fraud case but route honest claims to investigators, mostly by claiming a
contradiction between documents that is not there. Across both sets, 100 of 120 runs were correct.

## Second unseen set, and the test data defect
[fresh.jsonl](../fresh.jsonl): twenty claims drafted by Claude, reviewed by the user, written to measure
a check that routed claims must quote their evidence (D-023).

| Run | Model | Change | Accuracy | Clause cited | Fraud recall | False routes |
|---|---|---|---|---|---|---|
| [fresh-before](fresh-before.md) | gpt-4o | Code before the evidence check, old test data | 75%, 75%, 75% | 80%, 100%, 90% | 100%, 100%, 100% | 33%, 33%, 33% |
| [fresh-after](fresh-after.md) | gpt-4o | With the evidence check (D-023), old test data | 70%, 75%, 80% | 90%, 80%, 80% | 100%, 100%, 100% | 40%, 33%, 27% |
| [fresh2-before](fresh2-before.md) | gpt-4o | Code before the evidence check, **corrected test data** | 85%, 85%, 85% | 100%, 100%, 100% | 100%, 100%, 100% | 13%, 13%, 13% |

- **The evidence check made no measurable difference on the old data** (45 of 60 correct both ways):
  the model supplies real quotes that do not conflict. **It has not been measured on the corrected
  data.** The re-score failed because the OpenAI account ran out of credit. Treat the check as unproven.
- **The test data contradicted itself.** Every claim had the location "Elm Road", and some damage
  descriptions disagreed with the narrative, so models saw contradictions the data created. Correcting
  this lifted the same cases from 75% to 85% accuracy and cut false routes from 33% to 13%, with no
  change to the agents or the expected answers.
- **All earlier runs above used the faulty data**, so the practice and first unseen scores are probably
  too low, and are not comparable with the corrected-data run.

## Third unseen set: the contradiction check
[third.jsonl](../third.jsonl): twenty claims drafted by Claude and reviewed by the user with no changes,
scored without and then with the second-model check (D-024).

| Run | Model | Change | Accuracy | Clause cited | Fraud recall | False routes | Correct |
|---|---|---|---|---|---|---|---|
| [third-before](third-before.md) | gpt-4o | Without the check | 75%, 75%, 70% | 100%, 90%, 90% | 80%, 80%, 80% | 20%, 13%, 20% | 44/60 |
| [third-after](third-after.md) | gpt-4o | With the check (D-024) | 80%, 75%, 75% | 90%, 90%, 100% | 60%, 60%, 60% | 0%, 0%, 7% | 46/60 |
| [third-rerun](third-rerun.md) | gpt-4o | Repeat of "with the check", same commit | 80%, 70%, 70% | 90%, 90%, 90% | 60%, 60%, 60% | 0%, 7%, 7% | 44/60 |

- **Fewer honest claims are routed, and one more fraud case is missed.** The check rejected the false
  contradictions (T03, T05) and upheld the real ones (T16, T18, T20).
- **T19 (repeated claims) was lost because of the retry:** the drafter named "documents contradict",
  the check rightly found no contradiction, and the second draft did not return to "repeated claims".
- **T17 is missed both ways.** The estimate's text gives an inspection date before the loss, but the
  code only compares each document's date field, so it rejects the route.
- **T12 is denied every time**, where the expected answer is "flag".
- Neither fault is fixed: this set has now been seen.
- **The repeat run agrees: the targets are not met.** Across the six "with the check" rounds,
  accuracy is 90/120 (75%) and fraud recall 60% in every round. T02, T12, T17 and T19 were missed in
  all three repeat rounds.
- **Rules-only fallbacks were 3/20 in each repeat round**, where the model's drafts failed validation:
  T02 and T17 every time, with T19 in rounds 1 and 3 and T11 in round 2. The earlier run had 2, 2
  and 1.

## Reading all the runs
- Rules, instructions and fixes were chosen after reading misses on these 20 cases. The later
  scores therefore overstate performance on new claims, which has not been measured.
- Expected answers did not change between these runs. One earlier run, made when the case text
  said it was synthetic, is in the git history only.
- The success criteria and statement of work refer to a larger suite (150 cases) than these 20.
