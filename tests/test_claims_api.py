"""Run from the ClaimSense folder:  python3 -m unittest discover -s tests -t tests -v"""
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from claims_management.auth import issue_token  # noqa: E402
from claims_management.config import Settings  # noqa: E402
from claims_management.db import AgentRecommendationRow, AuditRow  # noqa: E402
from claims_management.main import create_app  # noqa: E402
from claims_management.seed import seed  # noqa: E402

SECRET = "test-only-secret-" + "x" * 32
KEYS = {name: f"test-{name}-key-" + "k" * 32 for name in ("gateway", "documents", "policy")}
CLAIM = "CLM-2024-2822"
URL = f"/claims/{CLAIM}/agent-recommendation"
BODY = {"outcome": "deny", "reasoning": "Loss is after the policy term.",
        "citations": [{"kind": "clause", "ref_id": "CLS-PER-006"}],
        "produced_by": "model", "confidence": "high"}


class ClaimsApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(Settings(f"sqlite:///{self.tmp.name}/t.db", SECRET, KEYS))
        seed(self.app.state.sessions)
        self.client = TestClient(self.app, headers={"X-Service-Key": KEYS["gateway"]})

    def tearDown(self):
        self.app.state.sessions.kw["bind"].dispose()
        self.tmp.cleanup()

    def auth(self, user="agent-1", role="agent_service", key=None, **kw):
        headers = {"Authorization": f"Bearer {issue_token(SECRET, user, role, **kw)}"}
        if key:
            headers["Idempotency-Key"] = key
        return headers

    def versions(self):
        with self.app.state.sessions() as session:
            return [r.version for r in session.scalars(select(AgentRecommendationRow))]

    def test_direct_callers_are_refused_and_only_the_gateway_writes(self):
        direct = TestClient(self.app)
        r = direct.get(f"/claims/{CLAIM}", headers=self.auth("adj-1", "adjuster"))
        self.assertEqual((r.status_code, r.json()["code"]), (403, "unknown_caller"))
        self.assertNotIn("pothole", r.text)
        headers = {**self.auth(key="key-00001"), "X-Service-Key": KEYS["documents"]}
        self.assertEqual(self.client.put(URL, json=BODY, headers=headers).status_code, 403)
        self.assertEqual(self.versions(), [])

    def test_health_needs_no_token(self):
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_missing_bad_and_expired_tokens_are_401(self):
        url = f"/claims/{CLAIM}"
        self.assertEqual(self.client.get(url).status_code, 401)
        bad = {"Authorization": "Bearer nonsense"}
        self.assertEqual(self.client.get(url, headers=bad).status_code, 401)
        expired = self.auth("adj-1", "adjuster", minutes=-1)
        self.assertEqual(self.client.get(url, headers=expired).status_code, 401)

    def test_assigned_adjuster_reads_every_field(self):
        r = self.client.get(f"/claims/{CLAIM}", headers=self.auth("adj-1", "adjuster"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.json()), {
            "ClaimID", "PolicyID", "ClaimantToken", "RepairEstimate", "ClaimDate", "IncidentDetails", "ClaimStatus", "ClaimHistory",
            "AdjusterDecisions", "AgentRecommendedDecision"})

    def test_unassigned_user_gets_no_data_and_is_audited(self):
        r = self.client.get(f"/claims/{CLAIM}", headers=self.auth("adj-2", "adjuster"))
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("pothole", r.text)
        missing = self.client.get("/claims/CLM-2099-0000",
                                  headers=self.auth("adj-2", "adjuster"))
        self.assertEqual(missing.status_code, 403)  # existence is not revealed
        with self.app.state.sessions() as session:
            results = [a.result for a in session.scalars(select(AuditRow))]
        self.assertEqual(results, ["forbidden", "forbidden"])

    def test_list_is_filtered_and_auditor_sees_all(self):
        mine = self.client.get("/claims", headers=self.auth("adj-2", "adjuster")).json()
        self.assertEqual([c["ClaimID"] for c in mine["items"]], ["CLM-2024-3002"])
        every = self.client.get("/claims", headers=self.auth("aud-1", "auditor")).json()
        self.assertEqual(every["total"], 3)

    def test_only_agent_service_with_access_may_write(self):
        for user, role in [("adj-1", "adjuster"), ("aud-1", "auditor"),
                           ("agent-2", "agent_service")]:
            r = self.client.put(URL, json=BODY, headers=self.auth(user, role, key="key-00001"))
            self.assertEqual(r.status_code, 403, user)
        self.assertEqual(self.versions(), [])

    def test_replay_returns_first_response_and_writes_once(self):
        headers = self.auth(key="key-00001")
        first = self.client.put(URL, json=BODY, headers=headers)
        again = self.client.put(URL, json=BODY, headers=headers)
        self.assertEqual((first.status_code, again.status_code), (200, 200))
        self.assertEqual(first.json(), again.json())
        self.assertEqual(again.headers["Idempotent-Replayed"], "true")
        self.assertEqual(self.versions(), [1])

    def test_timestamps_read_back_as_utc(self):
        written = self.client.put(URL, json=BODY, headers=self.auth(key="key-00001")).json()
        claim = self.client.get(f"/claims/{CLAIM}", headers=self.auth()).json()
        self.assertEqual(claim["AgentRecommendedDecision"]["created_at"], written["created_at"])
        for entry in claim["ClaimHistory"]:
            self.assertTrue(entry["occurred_at"].endswith("Z"), entry)

    def test_same_key_different_body_or_claim_is_409(self):
        headers = self.auth(key="key-00001")
        self.client.put(URL, json=BODY, headers=headers)
        changed = self.client.put(URL, json={**BODY, "outcome": "approve"}, headers=headers)
        other = self.client.put("/claims/CLM-2024-3001/agent-recommendation",
                                json=BODY, headers=headers)
        self.assertEqual((changed.status_code, other.status_code), (409, 409))
        self.assertEqual(self.versions(), [1])

    def test_new_key_adds_version_without_touching_status_or_adjuster_decisions(self):
        self.client.put(URL, json=BODY, headers=self.auth(key="key-00001"))
        self.client.put(URL, json={**BODY, "outcome": "flag"},
                        headers=self.auth(key="key-00002"))
        claim = self.client.get(f"/claims/{CLAIM}", headers=self.auth()).json()
        self.assertEqual(claim["AgentRecommendedDecision"]["version"], 2)
        self.assertEqual(claim["AgentRecommendedDecision"]["outcome"], "flag")
        self.assertEqual(claim["ClaimStatus"], "open")
        self.assertEqual(claim["AdjusterDecisions"], [])
        self.assertEqual(len(claim["ClaimHistory"]), 3)

    def test_invalid_writes_are_rejected(self):
        no_key = self.client.put(URL, json=BODY, headers=self.auth())
        no_citation = self.client.put(URL, json={**BODY, "citations": []},
                                      headers=self.auth(key="key-00001"))
        extra = self.client.put(URL, json={**BODY, "ClaimStatus": "decided"},
                                headers=self.auth(key="key-00002"))
        self.assertEqual([r.status_code for r in (no_key, no_citation, extra)], [422] * 3)
        self.assertEqual(self.versions(), [])

    def test_concurrent_duplicates_write_once(self):
        headers = self.auth(key="key-00001")
        with ThreadPoolExecutor(8) as pool:
            codes = list(pool.map(
                lambda _: self.client.put(URL, json=BODY, headers=headers).status_code, range(8)))
        self.assertEqual(codes, [200] * 8)
        self.assertEqual(self.versions(), [1])


if __name__ == "__main__":
    unittest.main()
