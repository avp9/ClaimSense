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
| decision accuracy | approve / deny / flag / route | **not run: the real model is not scored yet** |

**A passing gate does not mean the 90% accuracy target is met.**

## Scoring the agents (`score.py`)
The gate above tests code. This scores the model's decisions on the same 20 cases.

```bash
python3 -m evals.score
```
Three rounds, about 10 minutes, costs money and sends synthetic case data to OpenAI and LangSmith.
`--model fake --no-langsmith --repeats 1` is free and offline. `--only E01` runs one case.
`--save NAME` writes `evals/results/NAME.md` and `.json`; git ignores them unless listed in `.gitignore`. Past runs are compared in [results/README.md](results/README.md).

- A target is met only if **every** round meets it. A rules fallback counts as a miss.
- Each version of `cases.jsonl` becomes its own LangSmith dataset.
- CI does not run this: it has no keys. A bad score therefore does not block a merge yet.
- Prompts tuned against these cases will score better here than on new claims. The routing and
  planted-instruction rules were tuned this way (D-020).

## Unseen cases (`holdout.jsonl`)
20 more claims, kept out of all tuning, scored with `--holdout`. See
[holdout-review.md](holdout-review.md). Do not change prompts or rules to suit them.

## Second unseen set (`fresh.jsonl`)
Written to measure the contradiction check (D-023), with a review sheet in
[fresh-review.md](fresh-review.md). Score with `--fresh`. Do not tune to it.

## Third unseen set (`third.jsonl`)
Written to measure the contradiction check (D-024), with a review sheet in
[third-review.md](third-review.md). Score with `--third`. Do not tune to it.

## Test data hygiene
Every claim has the location "Not recorded", and each case's damage description must agree with its
narrative and documents. Otherwise a model sees a contradiction that the test data created. This
was wrong until 2026-12-17, so scores before then are not comparable (see `results/README.md`).

## Gold file (`cases.jsonl`)
One case per line: `id`, `expected_outcome`, `adversarial`, `rationale`, `input` (claim, policy,
documents), `expected_facts`, `search_query`, `expected_clauses`, `must_not_contain`.

All cases are invented. The claim data does not say so, because a model treats such labels as
evidence. Change an expected value only when the case is wrong, never to make a failing build pass.

## Limits
- **Labels are drafted, not adjudicated.** Expected clauses and search questions need review.
- Retrieval is lenient: the questions were written by someone who had seen the clause wording.
- Injection cases only prove that computed facts ignore the narrative. Whether a model obeys
  injected text, and `must_not_contain`, are checked once agents exist.
- Claim history (E17) and prior claims (E02) are not computed by any service yet.
- E08 assumes the claimant was the driver.
