# Policy administration service

Read-only policy and clause lookup for a claim.

## Run
Users and agents go through the gateway (see `gateway/README.md`). This service accepts calls
only from the gateway. From the `ClaimSense` folder:

```bash
./start_all.sh
```

## API (all need a token)
| Path | Returns |
|---|---|
| `GET /claims/{claim_id}/policy` | policy, and whether it was in force on the incident date |
| `GET /claims/{claim_id}/policy/clauses?query=&top_k=` | matching clauses from this policy only |
| `GET /claims/{claim_id}/policy/clauses/{clause_id}` | one clause, to check a citation |

## Rules
- In force is calculated from term and cancellation dates (`rules.py`). `status_field` is ignored.
  Term dates are inclusive, and a cancellation applies from its own day (assumed).
- Search is keyword matching (`search.py`). It misses wording that uses different words.
  pgvector (D-009) is the intended replacement.
- Policies and clauses are invented.
