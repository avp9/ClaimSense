"""Request IDs, review figures, alarms and the Operations page (D-028)."""
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete, select  # noqa: E402

from agents import run as runner  # noqa: E402
from agents.gateway_client import GatewayClient  # noqa: E402
from agents.model import FakeModel  # noqa: E402
from common.auth import issue_token  # noqa: E402
from gateway import ops  # noqa: E402
from gateway.db import AlarmRow, RequestRow, ReviewRow  # noqa: E402
from gateway.seed import DEMO_USERS  # noqa: E402
from test_web import SECRET, build_stack  # noqa: E402

CLAIM = "CLM-2025-1001"


class Args:
    save = True


def report(**changes) -> dict:
    return {"run_id": str(uuid.uuid4()), "claim_id": CLAIM, "model": "m", "duration_ms": 1000,
            "input_tokens": 10, "output_tokens": 5, "redrafts": 0, "fallback": False, **changes}


class OpsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.apps, passwords = build_stack(Path(self.tmp.name))
        self.gateway = self.apps[-1]
        self.client = TestClient(self.gateway)
        self.users = {}
        for email, _, role in DEMO_USERS:
            token = self.client.post("/api/login", json={
                "email": email, "password": passwords[email]}).json()["token"]
            self.users[role] = {"Authorization": f"Bearer {token}"}
        self.agent = {"Authorization": f"Bearer {issue_token(SECRET, 'agent-1', 'agent_service')}"}

    def tearDown(self):
        for app in self.apps:
            app.state.sessions.kw["bind"].dispose()
        self.tmp.cleanup()

    def operations(self):
        return self.client.get("/api/ops", headers=self.users["auditor"]).json()

    def active(self):
        return {a["name"] for a in self.operations()["alarms"] if not a["cleared_at"]}

    def rows(self, model):
        with self.gateway.state.sessions() as session:
            return session.scalars(select(model)).all()

    def stop(self, name):
        def refuse(request):
            raise httpx.ConnectError("stopped", request=request)
        working = self.gateway.state.upstreams[name]
        self.gateway.state.upstreams[name] = httpx.Client(
            base_url="http://stopped", transport=httpx.MockTransport(refuse))
        return lambda: self.gateway.state.upstreams.__setitem__(name, working)

    def test_only_the_auditor_sees_operations(self):
        for role, headers in self.users.items():
            status = self.client.get("/api/ops", headers=headers).status_code
            self.assertEqual(status, 200 if role == "auditor" else 403, role)

    def test_a_stopped_service_raises_one_alarm_that_clears_and_stays_in_the_history(self):
        self.assertEqual(self.active(), set())
        start = self.stop("policy")
        self.assertIn("policy_down", self.active())
        ops.check(self.gateway)
        self.assertEqual([a.name for a in self.rows(AlarmRow)], ["policy_down"])
        start()
        self.assertEqual(self.active(), set())
        self.assertIsNotNone(self.rows(AlarmRow)[0].cleared_at)

    def test_failing_requests_raise_the_error_alarm(self):
        start = self.stop("claims")
        for _ in range(5):
            self.assertEqual(self.client.get("/api/claims", headers=self.users["adjuster"])
                             .status_code, 503)
        self.assertLessEqual({"errors", "claims_down"}, self.active())
        self.assertIsNone(self.operations()["confirmations"])  # the page still loads
        start()

    def test_slow_reviews_and_fallbacks_raise_alarms(self):
        for _ in range(3):
            body = report(duration_ms=61_000, fallback=True)
            self.assertEqual(self.client.post("/reviews", json=body, headers=self.agent).json(),
                             {"recorded": True})
        self.assertEqual(self.client.post("/reviews", json=body, headers=self.agent).json(),
                         {"recorded": False})  # a resend is not counted twice
        self.assertEqual(len(self.rows(ReviewRow)), 3)
        self.assertEqual(self.active(), {"slow_reviews", "ai_fallback"})
        with self.gateway.state.sessions.begin() as session:
            session.execute(delete(ReviewRow))
        self.assertEqual(self.active(), set())

    def test_people_cannot_report_reviews(self):
        for headers in self.users.values():
            self.assertEqual(self.client.post("/reviews", json=report(), headers=headers)
                             .status_code, 403)

    def test_recorded_requests_hold_no_claim_ids(self):
        self.client.get(f"/api/claims/{CLAIM}", headers=self.users["auditor"])
        routes = [r.route for r in self.rows(RequestRow)]
        self.assertIn("/api/claims/{claim_id}", routes)
        self.assertNotIn(CLAIM, " ".join(routes))

    def test_one_request_id_follows_the_call_to_the_services(self):
        reply = self.client.get(f"/api/claims/{CLAIM}", headers={
            **self.users["auditor"], "X-Request-ID": str(uuid.uuid4())})
        request_id = reply.headers["X-Request-ID"]
        claims = self.apps[0]
        with claims.state.sessions() as session:
            row = claims.state.audit_model
            seen = session.scalars(select(row).where(row.request_id == request_id)).all()
        self.assertTrue(seen)

    def test_an_outsider_cannot_choose_the_request_id(self):
        mine = str(uuid.uuid4())
        for app in (self.gateway, self.apps[0]):  # public, and a service without its key
            reply = TestClient(app).get("/claims", headers={"X-Request-ID": mine})
            self.assertNotEqual(reply.headers["X-Request-ID"], mine)

    def test_a_review_is_recorded_and_the_decision_is_compared_with_it(self):
        token = issue_token(SECRET, "agent-1", "agent_service")
        state = runner.review(CLAIM, Args, FakeModel(), GatewayClient(self.client, token), None)
        self.assertEqual([r.claim_id for r in self.rows(ReviewRow)], [CLAIM])
        before = self.operations()["confirmations"]
        reply = self.client.post(f"/api/claims/{CLAIM}/decision", json={
            "outcome": state.recommendation.outcome.value, "reasoning": "Agreed with the draft."},
            headers={**self.users["adjuster"], "Idempotency-Key": "ops-test-decision"})
        self.assertEqual(reply.status_code, 200, reply.text)
        after = self.operations()["confirmations"]
        self.assertEqual(after["confirmed"], before["confirmed"] + 1)
        self.assertEqual(after["rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
