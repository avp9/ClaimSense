# Agent pipeline

A LangGraph `StateGraph` that reads a claim through the gateway and writes a **draft** recommendation.

```
load_dossier → reader* → retrieve_clauses → coverage* → risk* → drafter* → validate → save_draft
                                                                              ├─ rejected once → drafter
                                                                              └─ rejected twice, or a model fails → fallback
```
`*` model node. Everything else is code.

The model is OpenAI `gpt-4o-mini` by default (`CLAIMSENSE_MODEL` changes it). `FakeModel` is used by tests.
To go through OpenRouter instead, set `CLAIMSENSE_PROVIDER=openrouter` and `OPENROUTER_API_KEY`
(keys start with `sk-or-`). Claim data then passes through OpenRouter as well as the model vendor.

## Run
Put your keys in `ClaimSense/.env` (ignored by Git):
```
OPENAI_API_KEY=...
LANGSMITH_API_KEY=...
```
Start the services (`./start_all.sh` or `./up.sh`), then from the `ClaimSense` folder:

```bash
python3 -m agents.run CLM-2024-2822
python3 -m agents.run --all --save --model fake   # every assigned claim; fills the Operations page
```
- `--save` stores the draft, with the model name and trace ID
- `--model fake` costs nothing and sends nothing
- `--no-trace` uses the model without LangSmith

If a model call fails, for example with an expired key, you still get a rules-only verdict and the
output says `Model unavailable`.

## What is sent out
| To | What |
|---|---|
| OpenAI, or OpenRouter when chosen | claim details, document text, policy clauses (`model_context` in `graph.py`) |
| LangSmith | the graph state and each model call, project `claimsense` |

Claimant tokens, claim history, past decisions and listed drivers are masked in traces (`tracing.py`).
Error messages are not masked. **Synthetic data only.**

## What code enforces (`rules.py`)
| Computed fact | Allowed outcome |
|---|---|
| Policy not in force | deny, citing the period or cancellation clause |
| Possible total loss, missing documents, or claimant not a listed driver | anything except approve |

- A route on a claimed contradiction is checked by a second model that sees only the quoted passages.
- The policy's exclusions are always read, whatever the clause search returns.
- Cited clauses must have been retrieved; cited documents and fields must exist; quotes must match.
- Approve and deny need a clause citation.
- The fallback only denies (not in force) or flags. It never approves or routes.

## Files
`state.py` typed state and node answers · `model.py` OpenAI and fake models · `prompts.py` instructions · `tracing.py` masked tracing · `env.py` reads `.env` · `graph.py` nodes and
edges · `rules.py` limits, validator, fallback · `gateway_client.py` the only way out · `run.py` command line
