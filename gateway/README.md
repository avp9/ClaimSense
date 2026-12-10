# Gateway and claim assembler

The only service users and agents call.

## Run everything
From the `ClaimSense` folder:

```bash
./start_all.sh
```
Gateway on 8000; services on 8001-8003. Change with `--port`, `--claims-port`,
`--documents-port`, `--policy-port`. Ctrl+C stops all four.
API docs: http://127.0.0.1:8000/docs

## Run in containers instead
Needs Docker. Only the gateway is reachable, on your machine only.

```bash
./up.sh
```
```bash
scripts/smoke_test.sh
```
```bash
./up.sh --down
```
Use `--port` to change the port. Data is kept in Docker volumes across restarts. After a
database table changes, run `./up.sh --reset`, which deletes the container data.

With the containers running, get a token with:
```bash
TOKEN=$(./up.sh --token adj-1 adjuster)
```
Then use the same `curl` requests as below.

## Try it (second terminal, same folder)
```bash
TOKEN=$(python3 -m claims_management.tokens --user adj-1 --role adjuster)
```
```bash
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/claims/CLM-2024-2822/dossier
```
```bash
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/missing-documents
```

Write a draft recommendation as the agent:
```bash
AGENT=$(python3 -m claims_management.tokens --user agent-1 --role agent_service)
```
```bash
curl -X PUT http://127.0.0.1:8000/claims/CLM-2024-2822/agent-recommendation \
  -H "Authorization: Bearer $AGENT" \
  -H "Idempotency-Key: demo-key-0001" \
  -H "Content-Type: application/json" \
  -d '{"outcome":"deny","reasoning":"Loss is after the policy term.","citations":[{"kind":"clause","ref_id":"CLS-PER-006"}],"produced_by":"model","confidence":"high"}'
```

## API (all need a token)
| Method and path | Returns |
|---|---|
| `GET /claims` | your claims |
| `GET /claims/{claim_id}/dossier` | claim, documents, policy and computed facts |
| `GET /claims/{claim_id}/documents/{document_id}/content` | one file |
| `GET /claims/{claim_id}/clauses?query=&top_k=` | matching clauses |
| `GET /claims/{claim_id}/clauses/{clause_id}` | one clause |
| `GET /missing-documents` | your claims with gaps |
| `PUT /claims/{claim_id}/agent-recommendation` | idempotent write (`agent_service`) |

## Computed facts (`facts.py`)
| Fact | Rule |
|---|---|
| `in_force_on_incident_date` | from policy dates |
| `claimant_is_listed_driver` | claimant is on the policy's driver list. Who actually drove is not recorded |
| `repair_percent_of_value` | whole percent, rounded down; empty without an estimate |
| `possible_total_loss` | repair is 75% of vehicle value or more |
| `missing_documents` | from the document rules |

Document text is returned as `untrusted_text`: data to read, never instructions.
If any service cannot be reached, the dossier is a 503 with nothing partial.

## Service keys
Each service accepts only known callers, identified by the `X-Service-Key` header.
The start scripts create the keys in `.service_key_*` files. This stops direct HTTP calls;
it does not protect against someone who can read those files.
