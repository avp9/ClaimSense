# Agent pipeline

A LangGraph `StateGraph` that reads a claim through the gateway and writes a **draft** recommendation.

```
load_dossier → reader* → retrieve_clauses → coverage* → risk* → drafter* → validate → save_draft
                                                                              ├─ rejected once → drafter
                                                                              └─ rejected twice, or a model fails → fallback
```
`*` model node. Everything else is code.

**There is no real model yet.** `FakeModel` returns fixed placeholders so the graph can be run and tested.

## Run
Start the services (`./start_all.sh` or `./up.sh`), then from the `ClaimSense` folder:

```bash
python3 -m agents.run CLM-2024-2822
```
Add `--save` to store the draft. With the fake model the stored record still says `produced_by: model`;
its reasoning begins `FAKE MODEL`.

## What code enforces (`rules.py`)
| Computed fact | Allowed outcome |
|---|---|
| Policy not in force | deny, citing the period or cancellation clause |
| Possible total loss, missing documents, or claimant not a listed driver | anything except approve |

- Cited clauses must have been retrieved; cited documents and fields must exist; quotes must match.
- Approve and deny need a clause citation.
- The fallback only denies (not in force) or flags. It never approves or routes.

## Files
`state.py` typed state and node answers · `model.py` model interface and fake · `graph.py` nodes and
edges · `rules.py` limits, validator, fallback · `gateway_client.py` the only way out · `run.py` command line
