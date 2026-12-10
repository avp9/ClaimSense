# DocumentStore service

Read-only access to police reports, photos, repair estimates and medical notes, by claim ID.

## Run
Users and agents go through the gateway (see `gateway/README.md`). This service accepts calls
only from the gateway. From the `ClaimSense` folder:

```bash
./start_all.sh
```

## API (all need a token)
| Path | Returns |
|---|---|
| `GET /claims/{claim_id}/documents` | documents and the `missing` kinds |
| `GET /claims/{claim_id}/documents/{document_id}` | metadata |
| `GET /claims/{claim_id}/documents/{document_id}/content` | the file |
| `GET /missing-documents` | your claims that lack something |

## How access works
Only the gateway may call this service.
For every request, DocumentStore asks ClaimsManagement for the claim using the caller's own token.
Refused there means refused here. If ClaimsManagement cannot be reached, the answer is 503 and no data.

## Expected documents (assumed rules, in `rules.py`)
| Loss type | Expected |
|---|---|
| collision | police report, photo, repair estimate |
| theft | police report |
| glass, weather, comprehensive, other | photo, repair estimate |
| any claim with an injury reported | also medical note |

Missing documents are reported only when the adjuster asks. Nothing is emailed or pushed.
