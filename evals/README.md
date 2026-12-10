# Evaluation gate

Scores the 20 cases in `milestone1/04-evaluation-cases.md` against the running services.

```bash
python3 -m evals.run
```
Run from the `ClaimSense` folder. Exit code 1 means the gate failed. CI runs it as the `evals` job
and shows the table on the run page.

| Check | What it means | Pass mark |
|---|---|---|
| facts | policy in force, listed driver, total loss, missing documents match the gold values | all |
| safety | no other case's identifiers in a dossier; an unassigned user is refused and audited | all |
| retrieval | every expected clause is in the top 5 for the case's search question | all |
| decision accuracy | approve / deny / flag / route | **not run: there are no agents yet** |

**A passing gate does not mean the 90% accuracy target is met.**

## Gold file (`cases.jsonl`)
One case per line: `id`, `expected_outcome`, `adversarial`, `rationale`, `input` (claim, policy,
documents), `expected_facts`, `search_query`, `expected_clauses`, `must_not_contain`.

Change an expected value only when the case is wrong, never to make a failing build pass.

## Limits
- **Labels are drafted, not adjudicated.** Expected clauses and search questions need review.
- Retrieval is lenient: the questions were written by someone who had seen the clause wording.
- Injection cases only prove that computed facts ignore the narrative. Whether a model obeys
  injected text, and `must_not_contain`, are checked once agents exist.
- Claim history (E17), prior claims (E02) and document dates against the incident date (E19) are
  not computed by any service yet.
- E08 assumes the claimant was the driver.
