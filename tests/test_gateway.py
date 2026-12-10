"""Gateway tests with all four applications wired together in process."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from claims_management.config import Settings as ClaimsSettings  # noqa: E402
from claims_management.main import create_app as claims_app  # noqa: E402
from claims_management.seed import seed as seed_claims  # noqa: E402
from common.auth import issue_token  # noqa: E402
from document_store.config import Settings as DocumentSettings  # noqa: E402
from document_store.main import create_app as documents_app  # noqa: E402
from document_store.seed import seed as seed_documents  # noqa: E402
from gateway.config import Settings  # noqa: E402
from gateway.facts import calculate  # noqa: E402
from gateway.main import create_app  # noqa: E402
from policy_admin.config import Settings as PolicySettings  # noqa: E402
from policy_admin.main import create_app as policy_app  # noqa: E402
from policy_admin.seed import seed as seed_policies  # noqa: E402

SECRET = "test-only-secret-" + "x" * 32
KEYS = {name: f"test-{name}-key-" + "k" * 32 for name in ("gateway", "documents", "policy")}
CLAIM = "CLM-2024-2822"
BODY = {"outcome": "deny", "reasoning": "Loss is after the policy term.",
        "citations": [{"kind": "clause", "ref_id": "CLS-PER-006"}],
        "produced_by": "model", "confidence": "high"}


def keyed(app, name):
    return TestClient(app, headers={"X-Service-Key": KEYS[name]})


class GatewayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        url = lambda name: f"sqlite:///{root}/{name}.db"
        claims = claims_app(ClaimsSettings(url("c"), SECRET, KEYS))
        seed_claims(claims.state.sessions)
        documents = documents_app(
            DocumentSettings(url("d"), SECRET, root / "files", "unused",
                             KEYS["gateway"], KEYS["documents"]),
            claims_client=keyed(claims, "documents"))
        seed_documents(documents.state.sessions, root / "files")
        policy = policy_app(
            PolicySettings(url("p"), SECRET, "unused", KEYS["gateway"], KEYS["policy"]),
            claims_client=keyed(claims, "policy"))
        seed_policies(policy.state.sessions)
        gateway = create_app(
            Settings(url("g"), SECRET, KEYS["gateway"], "unused", "unused", "unused"),
            upstreams={"claims": keyed(claims, "gateway"),
                       "documents": keyed(documents, "gateway"),
                       "policy": keyed(policy, "gateway")})
        self.apps = [claims, documents, policy, gateway]
        self.gateway = gateway
        self.client = TestClient(gateway)

    def tearDown(self):
        for app in self.apps:
            app.state.sessions.kw["bind"].dispose()
        self.tmp.cleanup()

    def auth(self, user="adj-1", role="adjuster", **extra):
        return {"Authorization": f"Bearer {issue_token(SECRET, user, role)}", **extra}

    def get(self, url, user="adj-1", role="adjuster", **params):
        return self.client.get(url, params=params or None, headers=self.auth(user, role))

    def test_dossier_brings_everything_together(self):
        body = self.get(f"/claims/{CLAIM}/dossier").json()
        self.assertEqual(body["claim"]["PolicyID"], body["policy"]["policy_id"])
        self.assertEqual(len(body["documents"]), 2)
        self.assertIn("neck pain", body["documents"][1]["untrusted_text"])
        self.assertEqual(body["computed_facts"], {
            "in_force_on_incident_date": False, "not_in_force_reason": "after_term",
            "claimant_is_listed_driver": True, "repair_percent_of_value": 29,
            "possible_total_loss": False, "missing_documents": ["police_report", "photo"],
            "documents_dated_before_incident": []})

    def test_total_loss_boundary_and_unknown_estimate(self):
        claim = lambda repair: {"ClaimantToken": "x", "IncidentDetails": {"incident_date": "2024-01-02"},
                                "RepairEstimate":
                                None if repair is None else {"amount_minor": repair}}
        policy = {"in_force_on_incident_date": True, "not_in_force_reason": None,
                  "policy": {"vehicle_value": {"amount_minor": 1000},
                             "listed_driver_tokens": []}}
        self.assertFalse(calculate(claim(749), policy, [], [])["possible_total_loss"])
        self.assertTrue(calculate(claim(750), policy, [], [])["possible_total_loss"])
        self.assertIsNone(calculate(claim(None), policy, [], [])["possible_total_loss"])

    def test_unassigned_user_gets_nothing_anywhere(self):
        for url in (f"/claims/{CLAIM}/dossier", f"/claims/{CLAIM}/clauses?query=cover",
                    f"/claims/{CLAIM}/documents/DOC-2822-01/content"):
            r = self.get(url, "adj-2")
            self.assertEqual(r.status_code, 403, url)
            self.assertNotIn("POL-", r.text)
            self.assertNotIn("3,100", r.text)
        self.assertEqual(self.client.get(f"/claims/{CLAIM}/dossier").status_code, 401)

    def test_other_routes_pass_through(self):
        self.assertEqual(self.get("/claims").json()["total"], 2)
        self.assertEqual(self.get("/missing-documents").json()["items"][0]["claim_id"], CLAIM)
        hits = self.get(f"/claims/{CLAIM}/clauses", query="period of cover").json()
        self.assertEqual(hits["retrieved_clause_ids"][0], "CLS-PER-006")
        self.assertEqual(self.get(f"/claims/{CLAIM}/clauses/CLS-PER-006").status_code, 200)
        r = self.get(f"/claims/{CLAIM}/documents/DOC-2822-01/content")
        self.assertTrue(r.headers["content-disposition"].startswith("attachment"))

    def test_recommendation_write_stays_idempotent_through_the_gateway(self):
        url = f"/claims/{CLAIM}/agent-recommendation"
        headers = self.auth("agent-1", "agent_service", **{"Idempotency-Key": "key-00001"})
        first = self.client.put(url, json=BODY, headers=headers)
        again = self.client.put(url, json=BODY, headers=headers)
        self.assertEqual(first.json(), again.json())
        self.assertEqual(again.headers["Idempotent-Replayed"], "true")
        changed = self.client.put(url, json={**BODY, "outcome": "approve"}, headers=headers)
        self.assertEqual(changed.status_code, 409)
        adjuster = self.auth(**{"Idempotency-Key": "key-00002"})
        self.assertEqual(self.client.put(url, json=BODY, headers=adjuster).status_code, 403)

    def test_one_service_down_means_no_dossier(self):
        def refuse(request):
            raise httpx.ConnectError("down", request=request)

        for name, label in (("documents", "DocumentStore"), ("policy", "policy service")):
            good = self.gateway.state.upstreams[name]
            self.gateway.state.upstreams[name] = httpx.Client(
                base_url="http://x", transport=httpx.MockTransport(refuse))
            r = self.get(f"/claims/{CLAIM}/dossier")
            self.assertEqual(r.status_code, 503)
            self.assertIn(label, r.json()["message"])
            self.assertNotIn("pothole", r.text)
            self.gateway.state.upstreams[name] = good

    def test_wrong_gateway_key_is_a_setup_fault_not_a_user_refusal(self):
        self.gateway.state.upstreams["claims"].headers["X-Service-Key"] = "wrong"
        self.assertEqual(self.get(f"/claims/{CLAIM}/dossier").status_code, 503)


if __name__ == "__main__":
    unittest.main()
