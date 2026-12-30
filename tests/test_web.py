"""Sign-in, the access table and the screens' data, with all four applications in process."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from claims_management import demo as demo_claims  # noqa: E402
from claims_management.config import Settings as ClaimsSettings  # noqa: E402
from claims_management.main import create_app as claims_app  # noqa: E402
from claims_management.seed import seed as seed_claims  # noqa: E402
from common.auth import Principal, issue_token  # noqa: E402
from document_store import demo as demo_documents  # noqa: E402
from document_store.config import Settings as DocumentSettings  # noqa: E402
from document_store.main import create_app as documents_app  # noqa: E402
from gateway.access import AREAS, MATRIX, RESTRICTED, redact_claim  # noqa: E402
from gateway.config import Settings  # noqa: E402
from gateway.main import create_app  # noqa: E402
from gateway.seed import DEMO_USERS, load_passwords, seed as seed_users  # noqa: E402
from policy_admin import demo as demo_policies  # noqa: E402
from policy_admin.config import Settings as PolicySettings  # noqa: E402
from policy_admin.main import create_app as policy_app  # noqa: E402
from policy_admin.seed import seed as seed_policies  # noqa: E402

SECRET = "test-only-secret-" + "x" * 32
KEYS = {name: f"test-{name}-key-" + "k" * 32 for name in ("gateway", "documents", "policy")}
CLAIM = "CLM-2025-1004"  # has a fraud flag; Alice, Frank and Casey are assigned to it
# The client's table, with intake's fraud access since revoked: claims, payments, PII, fraud flags, policy, audit log.
TABLE = {"intake": "W-R--W", "adjuster": "WWR-R-", "fraud_investigator": "RRRWR-",
         "customer_service": "RRRRR-", "auditor": "RRRRRR"}
SECTIONS = {"claims": "claim", "payments": "payments", "pii": "claimant",
            "fraud": "fraud_flags", "policy": "policy", "audit": "audit_log"}


def keyed(app, name):
    return TestClient(app, headers={"X-Service-Key": KEYS[name]})


def build_stack(root: Path):
    """All four applications with the original and demo data, and the demo sign-ins."""
    url = lambda name: f"sqlite:///{root}/{name}.db"
    claims = claims_app(ClaimsSettings(url("c"), SECRET, KEYS))
    seed_claims(claims.state.sessions)
    demo_claims.seed(claims.state.sessions)
    documents = documents_app(
        DocumentSettings(url("d"), SECRET, root / "files", "unused",
                         KEYS["gateway"], KEYS["documents"]),
        claims_client=keyed(claims, "documents"))
    demo_documents.seed(documents.state.sessions, root / "files")
    policy = policy_app(
        PolicySettings(url("p"), SECRET, "unused", KEYS["gateway"], KEYS["policy"]),
        claims_client=keyed(claims, "policy"))
    seed_policies(policy.state.sessions)
    demo_policies.seed(policy.state.sessions)
    gateway = create_app(
        Settings(url("g"), SECRET, KEYS["gateway"], "unused", "unused", "unused"),
        upstreams={"claims": keyed(claims, "gateway"),
                   "documents": keyed(documents, "gateway"),
                   "policy": keyed(policy, "gateway")})
    passwords = load_passwords(root / "passwords")
    seed_users(gateway.state.sessions, passwords)
    return [claims, documents, policy, gateway], passwords


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.apps, cls.passwords = build_stack(Path(cls.tmp.name))
        cls.claims, gateway = cls.apps[0], cls.apps[-1]
        cls.client = TestClient(gateway)
        cls.users = {}
        for email, _, role in DEMO_USERS:
            reply = cls.client.post("/api/login",
                                    json={"email": email, "password": cls.passwords[email]})
            cls.users[role] = {"Authorization": f"Bearer {reply.json()['token']}"}
        agent = {"Authorization": f"Bearer {issue_token(SECRET, 'agent-1', 'agent_service')}",
                 "Idempotency-Key": "web-test-route"}
        saved = cls.client.put(f"/claims/{CLAIM}/agent-recommendation", headers=agent, json={
            "outcome": "route", "reasoning": "Police report contradicts the account.",
            "citations": [{"kind": "clause", "ref_id": "CLS-FRD-001"}],
            "produced_by": "model", "confidence": "high"})
        assert saved.status_code == 200, saved.text

    @classmethod
    def tearDownClass(cls):
        for app in cls.apps:
            app.state.sessions.kw["bind"].dispose()
        cls.tmp.cleanup()

    def get(self, role, url, **params):
        return self.client.get(url, params=params or None, headers=self.users[role])

    def test_the_access_table_matches_the_one_given(self):
        for role, cells in TABLE.items():
            self.assertEqual("".join(v or "-" for v in MATRIX[role]), cells, role)

    def test_every_cell_is_enforced_on_the_claim_screen(self):
        intake_claim = "CLM-2025-1001"  # intake is not assigned to the flagged claim
        for role, cells in TABLE.items():
            body = self.get(role, f"/api/claims/{intake_claim if role == 'intake' else CLAIM}").json()
            for area, cell in zip(AREAS, cells):
                readable = cell == "R" if area == "audit" else cell != "-"
                with self.subTest(role=role, area=area):
                    self.assertEqual(SECTIONS[area] in body, readable)

    def test_an_adjuster_is_not_told_why_a_claim_went_to_special_review(self):
        for url in (f"/api/claims/{CLAIM}", f"/claims/{CLAIM}/dossier"):
            body = self.get("adjuster", url).json()
            self.assertEqual(body["claim"]["AgentRecommendedDecision"], {"restricted": RESTRICTED})
            text = json.dumps(body)
            self.assertNotIn("contradicts the account", text)
            self.assertNotIn(": route", text)
            self.assertNotIn("fraud_flags", body)
        row = next(r for r in self.get("adjuster", "/api/claims").json()["items"]
                   if r["claim_id"] == CLAIM)
        self.assertEqual(row["recommendation"], RESTRICTED)
        self.assertNotIn("fraud_open", row)
        seen = self.get("fraud_investigator", f"/api/claims/{CLAIM}").json()
        self.assertEqual(seen["claim"]["AgentRecommendedDecision"]["outcome"], "route")
        self.assertEqual(seen["cited_clauses"][0]["clause_id"], "CLS-FRD-001")

    def test_intake_sees_no_fraud_flags(self):
        claim = "CLM-2025-1001"
        self.assertNotIn("fraud_flags", self.get("intake", f"/api/claims/{claim}").json())
        for row in self.get("intake", "/api/claims").json()["items"]:
            self.assertNotIn("fraud_open", row)
        referred = redact_claim(Principal("i", "intake"), {
            "AgentRecommendedDecision": {"outcome": "route", "confidence": "high", "version": 1},
            "AdjusterDecisions": [], "ClaimHistory": []})
        self.assertEqual(referred["AgentRecommendedDecision"], {"restricted": RESTRICTED})

    def test_intake_cannot_reach_policy_wording_by_any_route(self):
        claim = "CLM-2025-1001"
        for url in (f"/claims/{claim}/clauses", f"/claims/{claim}/clauses/CLS-COL-001"):
            self.assertEqual(self.get("intake", url, query="cover").status_code, 403, url)
        dossier = self.get("intake", f"/claims/{claim}/dossier").json()
        self.assertNotIn("policy", dossier)
        self.assertNotIn("in_force_on_incident_date", dossier["computed_facts"])

    def test_each_user_sees_only_assigned_claims_and_the_auditor_sees_all(self):
        ids = {role: {r["claim_id"] for r in self.get(role, "/api/claims").json()["items"]}
               for role in TABLE}
        self.assertEqual(len(ids["auditor"]), 15)  # three original claims and twelve demo ones
        for role in set(TABLE) - {"auditor"}:
            self.assertTrue(ids[role] < ids["auditor"], role)
            hidden = sorted(ids["auditor"] - ids[role])[0]
            self.assertEqual(self.get(role, f"/api/claims/{hidden}").status_code, 403, role)

    def test_the_list_carries_every_filter_status(self):
        statuses = {r["status"] for r in self.get("auditor", "/api/claims").json()["items"]}
        self.assertEqual(statuses, {"new", "in_review", "waiting_on_docs", "approved",
                                    "rejected", "closed"})

    def test_personal_data_never_reaches_the_ai_dossier(self):
        agent = {"Authorization": f"Bearer {issue_token(SECRET, 'agent-1', 'agent_service')}"}
        text = self.client.get(f"/claims/{CLAIM}/dossier", headers=agent).text
        for private in ("Tom Becker", "example.com", "Sample Street"):
            self.assertNotIn(private, text)
        self.assertEqual(self.client.get("/api/claims/CLM-2025-1001", headers=agent)
                         .json().get("claimant"), None)

    def test_records_cannot_be_read_around_the_gateway(self):
        reply = keyed(self.claims, "documents").get(f"/claims/{CLAIM}/records",
                                                    headers=self.users["auditor"])
        self.assertEqual(reply.status_code, 403)

    def test_sign_in_refuses_wrong_passwords_and_is_audited(self):
        for email in ("AliceAdjuster@claimsense.com", "nobody@claimsense.com"):
            reply = self.client.post("/api/login", json={"email": email, "password": "wrong"})
            self.assertEqual((reply.status_code, reply.json()["code"]), (401, "invalid_login"))
        entries = self.get("auditor", "/api/audit").json()["items"]
        self.assertIn("login_failed", [e["result"] for e in entries])
        self.assertNotIn("wrong", json.dumps(entries))
        self.assertEqual(self.get("adjuster", "/api/audit").status_code, 403)
        self.assertEqual(self.client.get("/api/claims").status_code, 401)

    def test_passwords_are_generated_kept_and_replaced(self):
        path = Path(self.tmp.name) / "other-passwords"
        first = load_passwords(path)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(load_passwords(path), first)  # kept between starts
        self.assertEqual(len(set(first.values())), len(DEMO_USERS))
        sessions = self.apps[-1].state.sessions
        email = DEMO_USERS[0][0]
        sign_in = lambda password: self.client.post(
            "/api/login", json={"email": email, "password": password}).status_code
        try:
            self.assertEqual(seed_users(sessions, first), len(DEMO_USERS))
            self.assertEqual(sign_in(self.passwords[email]), 401)  # the old one stops working
            self.assertEqual(sign_in(first[email]), 200)
        finally:
            seed_users(sessions, self.passwords)

    def test_pages_are_served_with_a_content_policy(self):
        for url in ("/", "/app.js", "/style.css"):
            reply = self.client.get(url)
            self.assertEqual(reply.status_code, 200)
            self.assertIn("default-src 'self'", reply.headers["content-security-policy"])
        self.assertNotIn("innerHTML", self.client.get("/app.js").text)


if __name__ == "__main__":
    unittest.main()
