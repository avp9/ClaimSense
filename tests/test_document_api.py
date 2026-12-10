"""DocumentStore tests. A real ClaimsManagement app, in process, acts as the guard."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from claims_management.config import Settings as ClaimsSettings  # noqa: E402
from claims_management.main import create_app as create_claims_app  # noqa: E402
from claims_management.seed import seed as seed_claims  # noqa: E402
from common.auth import issue_token  # noqa: E402
from document_store.config import Settings  # noqa: E402
from document_store.db import AuditRow  # noqa: E402
from document_store.main import create_app  # noqa: E402
from document_store.seed import seed  # noqa: E402

SECRET = "test-only-secret-" + "x" * 32
KEYS = {name: f"test-{name}-key-" + "k" * 32 for name in ("gateway", "documents", "policy")}
CLAIM = "CLM-2024-2822"


class DocumentApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.claims_app = create_claims_app(ClaimsSettings(f"sqlite:///{root}/c.db", SECRET, KEYS))
        seed_claims(self.claims_app.state.sessions)
        self.settings = Settings(f"sqlite:///{root}/d.db", SECRET, root / "files", "unused",
                                 KEYS["gateway"], KEYS["documents"])
        self.app = create_app(self.settings, claims_client=TestClient(
            self.claims_app, headers={"X-Service-Key": KEYS["documents"]}))
        seed(self.app.state.sessions, self.settings.files_dir)
        self.client = TestClient(self.app, headers={"X-Service-Key": KEYS["gateway"]})

    def tearDown(self):
        for app in (self.app, self.claims_app):
            app.state.sessions.kw["bind"].dispose()
        self.tmp.cleanup()

    def get(self, url, user="adj-1", role="adjuster"):
        token = issue_token(SECRET, user, role)
        return self.client.get(url, headers={"Authorization": f"Bearer {token}"})

    def test_list_shows_documents_and_what_is_missing(self):
        body = self.get(f"/claims/{CLAIM}/documents").json()
        self.assertEqual([d["kind"] for d in body["documents"]],
                         ["repair_estimate", "medical_note"])
        self.assertEqual(body["missing"], ["police_report", "photo"])

    def test_complete_claim_has_nothing_missing(self):
        self.assertEqual(self.get("/claims/CLM-2024-3001/documents").json()["missing"], [])

    def test_missing_report_covers_only_the_callers_claims(self):
        mine = self.get("/missing-documents").json()
        self.assertEqual(mine["claims_checked"], 2)
        self.assertEqual([i["claim_id"] for i in mine["items"]], [CLAIM])
        other = self.get("/missing-documents", "adj-2").json()
        self.assertEqual(other["items"][0]["missing"], ["repair_estimate"])
        everything = self.get("/missing-documents", "aud-1", "auditor").json()
        self.assertEqual(everything["claims_checked"], 3)

    def test_download_returns_file_with_safe_headers(self):
        r = self.get(f"/claims/{CLAIM}/documents/DOC-2822-01/content")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"3,100.00", r.content)
        self.assertTrue(r.headers["content-disposition"].startswith("attachment"))
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")

    def test_unassigned_user_gets_nothing_and_is_audited(self):
        for url in (f"/claims/{CLAIM}/documents",
                    f"/claims/{CLAIM}/documents/DOC-2822-01",
                    f"/claims/{CLAIM}/documents/DOC-2822-01/content"):
            r = self.get(url, "adj-2")
            self.assertEqual(r.status_code, 403, url)
            self.assertNotIn("DOC-2822", r.text)
            self.assertNotIn("3,100", r.text)
        with self.app.state.sessions() as session:
            results = [a.result for a in session.scalars(select(AuditRow))]
        self.assertEqual(results, ["forbidden"] * 3)

    def test_cannot_reach_another_claims_document(self):
        r = self.get("/claims/CLM-2024-3001/documents/DOC-2822-02/content")
        self.assertEqual(r.status_code, 404)

    def test_bad_token_and_bad_ids_are_rejected(self):
        self.assertEqual(self.client.get(f"/claims/{CLAIM}/documents").status_code, 401)
        self.assertEqual(self.get("/claims/CLM-1/documents").status_code, 422)
        self.assertEqual(self.get(f"/claims/{CLAIM}/documents/abc").status_code, 422)

    def test_altered_file_is_not_served(self):
        (self.settings.files_dir / CLAIM / "DOC-2822-01.txt").write_text("changed")
        r = self.get(f"/claims/{CLAIM}/documents/DOC-2822-01/content")
        self.assertEqual((r.status_code, r.json()["code"]), (500, "integrity_error"))

    def test_fails_closed_when_claims_service_is_down_or_broken(self):
        def refuse(request):
            raise httpx.ConnectError("down", request=request)

        for handler in (refuse, lambda request: httpx.Response(500)):
            self.app.state.claims = httpx.Client(
                base_url="http://claims", transport=httpx.MockTransport(handler))
            r = self.get(f"/claims/{CLAIM}/documents")
            self.assertEqual((r.status_code, r.json()["retryable"]), (503, True))
            self.assertNotIn("DOC-2822", r.text)

    def test_there_is_no_upload_route(self):
        methods = {m for path in self.app.openapi()["paths"].values() for m in path}
        self.assertEqual(methods, {"get"})


if __name__ == "__main__":
    unittest.main()
