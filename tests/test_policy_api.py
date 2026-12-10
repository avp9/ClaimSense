"""Policy service tests. A real ClaimsManagement app, in process, acts as the guard."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from claims_management.config import Settings as ClaimsSettings  # noqa: E402
from claims_management.main import create_app as create_claims_app  # noqa: E402
from claims_management.seed import POLICY_IDS, seed as seed_claims  # noqa: E402
from common.auth import issue_token  # noqa: E402
from policy_admin.config import Settings  # noqa: E402
from policy_admin.main import create_app  # noqa: E402
from policy_admin.rules import not_in_force_reason  # noqa: E402
from policy_admin.seed import CLAUSES, POLICIES, seed  # noqa: E402

SECRET = "test-only-secret-" + "x" * 32
KEYS = {name: f"test-{name}-key-" + "k" * 32 for name in ("gateway", "documents", "policy")}
LAPSED, ACTIVE, GLASS = "CLM-2024-2822", "CLM-2024-3001", "CLM-2024-3002"


class PolicyApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.claims_app = create_claims_app(ClaimsSettings(f"sqlite:///{root}/c.db", SECRET, KEYS))
        seed_claims(self.claims_app.state.sessions)
        self.app = create_app(Settings(f"sqlite:///{root}/p.db", SECRET, "unused",
                                       KEYS["gateway"], KEYS["policy"]),
                              claims_client=TestClient(
            self.claims_app, headers={"X-Service-Key": KEYS["policy"]}))
        seed(self.app.state.sessions)
        self.client = TestClient(self.app, headers={"X-Service-Key": KEYS["gateway"]})

    def tearDown(self):
        for app in (self.app, self.claims_app):
            app.state.sessions.kw["bind"].dispose()
        self.tmp.cleanup()

    def get(self, url, user="adj-1", role="adjuster", **params):
        token = issue_token(SECRET, user, role)
        return self.client.get(url, params=params, headers={"Authorization": f"Bearer {token}"})

    def test_active_status_does_not_mean_in_force(self):
        body = self.get(f"/claims/{LAPSED}/policy").json()
        self.assertEqual(body["policy"]["status_field"], "Active")
        self.assertFalse(body["in_force_on_incident_date"])
        self.assertEqual(body["not_in_force_reason"], "after_term")
        self.assertTrue(self.get(f"/claims/{ACTIVE}/policy").json()["in_force_on_incident_date"])

    def test_term_and_cancellation_boundaries(self):
        start, end = date(2024, 1, 1), date(2024, 12, 31)
        check = lambda day, cancelled=None: not_in_force_reason(day, start, end, cancelled)
        self.assertIsNone(check(start))
        self.assertIsNone(check(end))
        self.assertEqual(check(date(2023, 12, 31)), "before_term")
        self.assertEqual(check(date(2025, 1, 1)), "after_term")
        self.assertEqual(check(date(2024, 6, 1), date(2024, 6, 1)), "cancelled")
        self.assertIsNone(check(date(2024, 5, 31), date(2024, 6, 1)))

    def test_search_finds_the_expected_clause_first(self):
        for query, expected in [("period of cover start and end dates", "CLS-PER-006"),
                                ("courier delivery for payment", "CLS-USE-003"),
                                ("tyre wear and tear", "CLS-EXC-014")]:
            body = self.get(f"/claims/{ACTIVE}/policy/clauses", query=query).json()
            self.assertEqual(body["retrieved_clause_ids"][0], expected, query)

    def test_search_respects_top_k_and_returns_nothing_for_no_match(self):
        url = f"/claims/{ACTIVE}/policy/clauses"
        self.assertEqual(len(self.get(url, query="cover", top_k=3).json()["hits"]), 3)
        self.assertEqual(self.get(url, query="zeppelin").json()["hits"], [])
        self.assertEqual(self.get(url, query="cover", top_k=50).status_code, 422)

    def test_clauses_stay_inside_the_claims_policy(self):
        url = f"/claims/{GLASS}/policy/clauses"  # comprehensive only
        hits = self.get(url, "adj-2", query="collision damage excess").json()["hits"]
        self.assertFalse([h for h in hits if h["clause_id"].startswith("CLS-COL")])
        self.assertEqual(self.get(f"{url}/CLS-COL-001", "adj-2").status_code, 404)
        self.assertEqual(self.get(f"{url}/CLS-CMP-003", "adj-2").status_code, 200)

    def test_unassigned_user_gets_nothing(self):
        for url in (f"/claims/{LAPSED}/policy", f"/claims/{LAPSED}/policy/clauses/CLS-PER-006"):
            r = self.get(url, "adj-2")
            self.assertEqual(r.status_code, 403)
            self.assertNotIn("POL-", r.text)
        r = self.get(f"/claims/{LAPSED}/policy/clauses", "adj-2", query="cover")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get(f"/claims/{LAPSED}/policy").status_code, 401)

    def test_fails_closed_when_claims_service_is_down(self):
        def refuse(request):
            raise httpx.ConnectError("down", request=request)

        self.app.state.claims = httpx.Client(base_url="http://claims",
                                             transport=httpx.MockTransport(refuse))
        self.assertEqual(self.get(f"/claims/{ACTIVE}/policy").status_code, 503)

    def test_seed_data_is_consistent(self):
        known = {clause_id for clause_id, _, _ in CLAUSES}
        self.assertEqual(set(POLICY_IDS.values()), {p["policy_id"] for p in POLICIES})
        for policy in POLICIES:
            self.assertLessEqual(set(policy["clause_ids"]), known)

    def test_read_only(self):
        methods = {m for path in self.app.openapi()["paths"].values() for m in path}
        self.assertEqual(methods, {"get"})


if __name__ == "__main__":
    unittest.main()
