"""The write actions: who may do each, and what code refuses whoever asks."""
import json
import sys
import tempfile
import unittest
import uuid
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from common.auth import issue_token  # noqa: E402
from gateway.access import RESTRICTED  # noqa: E402
from gateway.seed import DEMO_USERS  # noqa: E402
from tests.test_web import SECRET, build_stack, keyed  # noqa: E402

ROLES = [role for _, _, role in DEMO_USERS]
EMAIL = {role: email.lower() for email, _, role in DEMO_USERS}
OPEN_CLAIM = "CLM-2025-1001"      # covered, $1,200 estimate, assigned to intake and adjuster
LAPSED_CLAIM = "CLM-2025-1007"    # already decided; its policy had ended
FLAGGED_CLAIM = "CLM-2025-1004"   # open fraud flag, assigned to the investigator
FORM = {"policy_id": "POL-9000001",
        "claimant": {"name": "Robin Vale", "email": "robin.vale@example.com",
                     "phone": "+1 555 0199", "address": "1 Sample Street"},
        "incident": {"incident_date": (date.today() - timedelta(days=2)).isoformat(),
                     "incident_time_local": "08:00", "loss_type": "collision",
                     "location": "Sample Road", "narrative": "I reversed into a post at home.",
                     "damage_description": "rear bumper", "injury_reported": False, "witnesses": 0},
        "repair_estimate_minor": 90_000}


class WriteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.apps, _ = build_stack(Path(self.tmp.name))
        self.client = TestClient(self.apps[-1])

    def tearDown(self):
        for app in self.apps:
            app.state.sessions.kw["bind"].dispose()
        self.tmp.cleanup()

    def auth(self, role, key=None):
        headers = {"Authorization": f"Bearer {issue_token(SECRET, EMAIL[role], role)}"}
        return {**headers, "Idempotency-Key": key or str(uuid.uuid4())}

    def post(self, role, url, body, key=None):
        return self.client.post(url, json=body, headers=self.auth(role, key))

    def view(self, role, claim):
        reply = self.client.get(f"/api/claims/{claim}", headers=self.auth(role))
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def decide(self, claim, outcome, role="adjuster"):
        return self.post(role, f"/api/claims/{claim}/decision",
                         {"outcome": outcome, "reasoning": "Checked against the documents."})

    def pay(self, claim, amount, key=None, role="adjuster"):
        return self.post(role, f"/api/claims/{claim}/payment",
                         {"amount_minor": amount, "status": "pending"}, key)

    def flag(self, claim, action, role="fraud_investigator"):
        return self.post(role, f"/api/claims/{claim}/fraud-flag",
                         {"action": action, "reason": "Accounts do not match."})

    def test_each_write_is_open_to_one_role_only(self):
        for role in ROLES:
            attempts = {"intake": lambda: self.post(role, "/api/claims", FORM),
                        "adjuster": lambda: self.decide(OPEN_CLAIM, "flag", role),
                        "fraud_investigator": lambda: self.flag(FLAGGED_CLAIM, "clear", role)}
            for owner, attempt in attempts.items():
                if role != owner:
                    with self.subTest(role=role, action=owner):
                        self.assertEqual(attempt().status_code, 403)
            if role != "adjuster":
                self.assertEqual(self.pay(OPEN_CLAIM, 100, role=role).status_code, 403, role)

    def test_the_screens_offer_only_what_the_role_may_do(self):
        offered = {role: {k for k, v in self.view(role, FLAGGED_CLAIM)["actions"].items() if v}
                   for role in ("adjuster", "fraud_investigator", "customer_service", "auditor")}
        self.assertEqual(offered, {"adjuster": {"decide", "pay"}, "fraud_investigator": {"flag"},
                                   "customer_service": set(), "auditor": set()})

    def test_intake_registers_a_claim_that_the_right_people_then_see(self):
        key = str(uuid.uuid4())
        first = self.post("intake", "/api/claims", FORM, key)
        self.assertEqual(first.status_code, 200, first.text)
        claim = first.json()["claim_id"]
        self.assertEqual(self.post("intake", "/api/claims", FORM, key).json()["claim_id"], claim)
        ids = {role: [r["claim_id"] for r in
                      self.client.get("/api/claims", headers=self.auth(role)).json()["items"]]
               for role in ROLES}
        for role in ("intake", "adjuster", "customer_service", "auditor"):
            self.assertEqual(ids[role].count(claim), 1, role)
        self.assertNotIn(claim, ids["fraud_investigator"])
        body = self.view("adjuster", claim)
        self.assertEqual((body["status"], body["claimant"]["name"]), ("waiting_on_docs", "Robin Vale"))
        self.assertFalse(body["computed_facts"]["claimant_is_listed_driver"])

    def test_an_existing_policyholder_is_recognised(self):
        form = {**FORM, "claimant": {**FORM["claimant"], "name": "dana whitlock"}}
        claim = self.post("intake", "/api/claims", form).json()["claim_id"]
        body = self.view("adjuster", claim)
        self.assertTrue(body["computed_facts"]["claimant_is_listed_driver"])
        self.assertEqual(body["claimant"]["email"], "dana.whitlock@example.com")  # not overwritten

    def test_a_claim_needs_a_real_policy_and_a_past_incident(self):
        unknown = self.post("intake", "/api/claims", {**FORM, "policy_id": "POL-1234567"})
        self.assertEqual(unknown.status_code, 404)
        later = (date.today() + timedelta(days=3)).isoformat()
        future = self.post("intake", "/api/claims",
                           {**FORM, "incident": {**FORM["incident"], "incident_date": later}})
        self.assertEqual(future.status_code, 422)

    def test_a_claim_is_decided_once(self):
        self.assertEqual(self.decide(OPEN_CLAIM, "approve").status_code, 200)
        self.assertEqual(self.view("adjuster", OPEN_CLAIM)["status"], "approved")
        self.assertEqual(self.decide(OPEN_CLAIM, "deny").status_code, 409)

    def test_cover_dates_are_decided_by_code(self):
        form = {**FORM, "policy_id": "POL-9000007"}  # its term ended on 2025-10-20
        claim = self.post("intake", "/api/claims", form).json()["claim_id"]
        refused = self.decide(claim, "approve")
        self.assertEqual(refused.status_code, 409)
        self.assertIn("not in force", refused.json()["message"])
        self.assertEqual(self.decide(claim, "deny").status_code, 200)

    def test_payments_need_approval_and_stay_under_the_ceiling(self):
        self.assertEqual(self.pay(OPEN_CLAIM, 100).status_code, 409)  # not approved yet
        self.decide(OPEN_CLAIM, "approve")
        self.assertEqual(self.view("adjuster", OPEN_CLAIM)["payable_minor"], 70_000)  # less deductible
        self.assertEqual(self.pay(OPEN_CLAIM, 70_001).status_code, 409)
        key = str(uuid.uuid4())
        for _ in range(2):  # the same request sent twice records one payment
            self.assertEqual(self.pay(OPEN_CLAIM, 50_000, key).status_code, 200)
        self.assertEqual(self.pay(OPEN_CLAIM, 60_000, key).status_code, 409)  # key reused
        self.assertEqual(self.pay(OPEN_CLAIM, 20_001).status_code, 409)
        self.assertEqual(self.pay(OPEN_CLAIM, 20_000).status_code, 200)
        body = self.view("adjuster", OPEN_CLAIM)
        self.assertEqual(([p["amount_minor"] for p in body["payments"]], body["payable_minor"]),
                         ([50_000, 20_000], 0))

    def test_an_open_fraud_flag_holds_approval_until_cleared(self):
        refused = self.decide(FLAGGED_CLAIM, "approve")
        self.assertEqual(refused.status_code, 409)
        self.assertNotIn("fraud", refused.json()["message"].lower())
        self.assertEqual(self.flag(FLAGGED_CLAIM, "raise").status_code, 409)  # already open
        self.assertEqual(self.flag(FLAGGED_CLAIM, "clear").status_code, 200)
        self.assertEqual(self.flag(FLAGGED_CLAIM, "clear").status_code, 409)
        self.assertEqual(self.decide(FLAGGED_CLAIM, "approve").status_code, 200)

    def test_a_referral_reaches_the_investigator_and_stays_hidden_from_others(self):
        self.assertEqual(self.decide(OPEN_CLAIM, "route").status_code, 200)
        seen = self.view("fraud_investigator", OPEN_CLAIM)
        self.assertEqual([f["status"] for f in seen["fraud_flags"]], ["open"])
        for role in ("adjuster", "intake"):
            body = self.view(role, OPEN_CLAIM)
            self.assertNotIn("fraud_flags", body)
            self.assertEqual(body["claim"]["AdjusterDecisions"][-1]["outcome"], RESTRICTED)
            text = json.dumps(body["claim"])
            for word in ('"route"', ": route", "Referred by", "fraud"):
                self.assertNotIn(word, text, role)

    def test_writes_cannot_go_around_the_gateway(self):
        reply = keyed(self.apps[0], "documents").post(
            f"/claims/{OPEN_CLAIM}/decisions", headers=self.auth("adjuster"),
            json={"outcome": "approve", "reasoning": "Direct call."})
        self.assertEqual(reply.status_code, 403)


if __name__ == "__main__":
    unittest.main()
