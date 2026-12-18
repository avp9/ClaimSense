# Evaluation runs, 2026-12-16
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

- Rules, instructions and fixes were chosen after reading misses on these 20 cases. The later
  scores therefore overstate performance on new claims, which has not been measured.
- Expected answers did not change between these runs. One earlier run, made when the case text
  said it was synthetic, is in the git history only.
- The success criteria and statement of work refer to a larger suite (150 cases) than these 20.
