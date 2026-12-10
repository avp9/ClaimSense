# ClaimsManagement service

## Run
Users and agents go through the gateway (see `gateway/README.md`). This service refuses calls
without a service key. From the `ClaimSense` folder:

```bash
python3 -m pip install -r requirements.txt
```
```bash
./start_all.sh
```

## API
| Method and path | Who | Notes |
|---|---|---|
| `GET /health` | anyone | no token |
| `GET /claims?limit=&offset=` | any role | only claims you may see |
| `GET /claims/{claim_id}` | any role with access | all claim fields, including `PolicyID` |
| `PUT /claims/{claim_id}/agent-recommendation` | `agent_service` with access, via the gateway only | needs `Idempotency-Key` (8–128 chars) |

| Write situation | Result |
|---|---|
| New key | 200, new version saved |
| Same key, same body | 200, first response, header `Idempotent-Replayed: true` |
| Same key, different body or claim | 409 |

Errors: 401 no valid token, 403 not entitled, 404 not found, 422 invalid request, 503 retry with the same key.

## Seeded access
| User | Claims |
|---|---|
| `adj-1`, `agent-1` | CLM-2024-2822, CLM-2024-3001 |
| `adj-2` | CLM-2024-3002 |
| any `auditor` | all |

## Tests
```bash
python3 -m unittest discover -s tests -t tests -v
```
