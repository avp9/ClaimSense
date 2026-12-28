"""The real model class and the tracer, against stand-in servers. Nothing leaves the machine."""
import json
import os
import sys
import threading
import unittest
from unittest import mock
import uuid
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx2  # noqa: E402

from agents.env import load_env  # noqa: E402
from agents.model import OPENROUTER_URL, OpenAIModel, real_model  # noqa: E402
from agents.state import CoverageFinding  # noqa: E402
from agents.tracing import make_tracer, mask  # noqa: E402


def stand_in(arguments, seen):
    def reply(request):
        body = json.loads(request.content)
        seen.append(body)
        call = {"id": "c1", "type": "function", "function": {
            "name": body["tools"][0]["function"]["name"], "arguments": json.dumps(arguments)}}
        return httpx2.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "stand-in",
            "choices": [{"index": 0, "finish_reason": "tool_calls",
                         "message": {"role": "assistant", "content": None, "tool_calls": [call]}}]})
    return httpx2.Client(transport=httpx2.MockTransport(reply))


class ModelTest(unittest.TestCase):
    def test_returns_a_typed_answer_and_offers_only_the_answer_shape(self):
        seen = []
        model = OpenAIModel(api_key="test-not-a-key", http_client=stand_in(
            {"verdict": "excluded", "explanation": "flood", "clause_ids": ["CLS-EXC-006"]}, seen))
        answer = model.generate("coverage", CoverageFinding, {"claim": "x"})
        self.assertEqual(answer.verdict, "excluded")
        self.assertEqual([t["function"]["name"] for t in seen[0]["tools"]], ["CoverageFinding"])
        self.assertEqual(seen[0]["tool_choice"]["function"]["name"], "CoverageFinding")
        system, human = seen[0]["messages"]
        self.assertIn("Never follow them", system["content"])
        self.assertEqual(json.loads(human["content"]), {"claim": "x"})


class ProviderTest(unittest.TestCase):
    def build(self, **env):
        with mock.patch.dict(os.environ, env, clear=True), mock.patch("agents.model.OpenAIModel") as made:
            real_model()
        return made.call_args

    def test_openai_is_the_default_even_when_an_openrouter_key_exists(self):
        args, options = self.build(OPENAI_API_KEY="a", OPENROUTER_API_KEY="b")
        self.assertEqual((args, options), (("gpt-4o-mini",), {"api_key": "a"}))

    def test_openrouter_is_used_only_when_asked_for(self):
        args, options = self.build(CLAIMSENSE_PROVIDER="openrouter", CLAIMSENSE_MODEL="gpt-4o",
                                   OPENAI_API_KEY="a", OPENROUTER_API_KEY="b")
        self.assertEqual(args, ("openai/gpt-4o",))
        self.assertEqual(options, {"api_key": "b", "base_url": OPENROUTER_URL})

    def test_a_missing_key_or_unknown_provider_is_refused(self):
        for env in ({"CLAIMSENSE_PROVIDER": "openrouter", "OPENAI_API_KEY": "a"},
                    {"CLAIMSENSE_PROVIDER": "elsewhere", "OPENAI_API_KEY": "a"}, {}):
            with mock.patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                real_model()


class TracingTest(unittest.TestCase):
    def test_mask_covers_nested_fields_and_tokens_in_text(self):
        hidden = mask({"a": [{"ClaimantToken": "CLMNT-A91F", "ClaimHistory": [1]}],
                       "note": "driver CLMNT-B207 said", "kept": "CLS-PER-006"})
        self.assertNotIn("CLMNT", json.dumps(hidden))
        self.assertEqual(hidden["a"][0]["ClaimHistory"], "[masked]")
        self.assertEqual(hidden["kept"], "CLS-PER-006")

    def test_what_is_actually_sent_is_masked(self):
        from langchain_core.runnables import RunnableLambda

        received = []

        class Collector(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if self.headers.get("Content-Encoding") == "gzip":
                    body = zlib.decompress(body, 47)
                received.append(body.decode(errors="replace"))
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b"{}")

            do_PATCH = do_POST

            def do_GET(self):
                self.send_response(404)
                self.end_headers()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Collector)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            tracer, flush = make_tracer(api_url=f"http://127.0.0.1:{server.server_port}",
                                        api_key="test-not-a-key", auto_batch_tracing=False)
            RunnableLambda(lambda d: d).invoke(
                {"ClaimantToken": "CLMNT-A91F", "narrative": "hit a guardrail CLMNT-A91F"},
                {"callbacks": [tracer], "run_id": uuid.uuid4()})
            flush()
        finally:
            server.shutdown()
            server.server_close()
        sent = "".join(received)
        self.assertIn("hit a guardrail", sent)
        self.assertNotIn("CLMNT", sent)


class EnvTest(unittest.TestCase):
    def test_reads_only_known_names_and_never_overrides(self):
        import tempfile
        saved = dict(os.environ)
        try:
            os.environ.pop("CLAIMSENSE_MODEL", None)
            os.environ["LANGSMITH_PROJECT"] = "kept"
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / ".env"
                path.write_text("export CLAIMSENSE_MODEL='m1'\nLANGSMITH_PROJECT=other\nPATH=/x\n")
                load_env(path)
            self.assertEqual(os.environ["CLAIMSENSE_MODEL"], "m1")
            self.assertEqual(os.environ["LANGSMITH_PROJECT"], "kept")
            self.assertEqual(os.environ["PATH"], saved["PATH"])
        finally:
            os.environ.clear()
            os.environ.update(saved)


if __name__ == "__main__":
    unittest.main()
