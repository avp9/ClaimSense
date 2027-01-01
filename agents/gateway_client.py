"""Everything the pipeline reads or writes goes through the gateway."""
import httpx


class GatewayError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code = status, code


class GatewayClient:
    def __init__(self, http: httpx.Client, token: str):
        self.http, self.auth = http, {"Authorization": f"Bearer {token}"}

    def _call(self, method: str, url: str, headers: dict | None = None, **kwargs) -> dict:
        reply = self.http.request(method, url, headers={**self.auth, **(headers or {})}, **kwargs)
        if reply.status_code != 200:
            body = reply.json()
            raise GatewayError(reply.status_code, body.get("code", "error"),
                               body.get("message", "Request failed."))
        return reply.json()

    def dossier(self, claim_id: str) -> dict:
        return self._call("GET", f"/claims/{claim_id}/dossier")

    def search(self, claim_id: str, query: str) -> list[dict]:
        return self._call("GET", f"/claims/{claim_id}/clauses", params={"query": query})["hits"]

    def clause(self, claim_id: str, clause_id: str) -> dict | None:
        try:
            return self._call("GET", f"/claims/{claim_id}/clauses/{clause_id}")
        except GatewayError as error:
            if error.status == 404:
                return None
            raise

    def assigned_claims(self) -> list[str]:
        page = self._call("GET", "/claims", params={"limit": 100})
        return [item["ClaimID"] for item in page["items"]]

    def report_review(self, body: dict) -> None:
        self._call("POST", "/reviews", json=body)

    def save_recommendation(self, claim_id: str, body: dict, key: str) -> dict:
        return self._call("PUT", f"/claims/{claim_id}/agent-recommendation", json=body,
                          headers={"Idempotency-Key": key})
