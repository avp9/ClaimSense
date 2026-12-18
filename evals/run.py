"""Evaluation gate: load the gold cases, call the gateway as a user would, score the answers.

    python3 -m evals.run          # exit code 1 if the gate fails

Scores what code does today. Decision accuracy is reported as not run until the model is scored.
"""
import base64
import hashlib
import json
import os
import sys
import tempfile
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

from claims_management.config import Settings as ClaimsSettings
from claims_management.db import ClaimAccessRow, ClaimRow
from claims_management.main import create_app as claims_app
from common.auth import issue_token
from document_store import storage
from document_store.config import Settings as DocumentSettings
from document_store.db import DocumentRow
from document_store.main import create_app as documents_app
from gateway.config import Settings as GatewaySettings
from gateway.db import AuditRow as GatewayAudit
from gateway.main import create_app as gateway_app
from policy_admin.config import Settings as PolicySettings
from policy_admin.db import ClauseRow, PolicyRow
from policy_admin.main import create_app as policy_app
from policy_admin.seed import CLAUSES

CASES = Path(__file__).with_name("cases.jsonl")
OUTCOMES = ("approve", "deny", "flag", "route")
TOP_K = 5
SECRET = "eval-only-secret-" + "x" * 32
KEYS = {name: f"eval-{name}-key-" + "k" * 32 for name in ("gateway", "documents", "policy")}
PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJ"
    "RU5ErkJggg==")


def load_cases(path: Path = CASES) -> list[dict]:
    """A short or lopsided case file must not pass quietly."""
    cases = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    prefix = {"holdout": "H", "fresh": "F", "third": "T"}.get(path.stem, "E")
    if [c["id"] for c in cases] != [f"{prefix}{n:02d}" for n in range(1, 21)]:
        raise ValueError(f"Expected cases {prefix}01 to {prefix}20, once each and in order.")
    if Counter(c["expected_outcome"] for c in cases) != {o: 5 for o in OUTCOMES}:
        raise ValueError("Expected five cases for each outcome.")
    return cases


def ids(case: dict) -> dict:
    n = int(case["id"][1:])
    return {"claim": f"CLM-2025-{n:04d}", "policy": f"POL-{9000 + n:07d}", "number": n}


def clause_ids(coverages: list[str]) -> list[str]:
    areas = {"PER", "EXC", "DRV", "USE", "FRD"}
    areas |= {"COL"} if "collision" in coverages else set()
    areas |= {"CMP"} if "comprehensive" in coverages else set()
    return [c for c, _, _ in CLAUSES if c.split("-")[1] in areas]


class Stack:
    """All four services in one process, on throwaway databases."""

    def __init__(self, root: Path, cases: list[dict]):
        url = lambda name: f"sqlite:///{root}/{name}.db"
        keyed = lambda app, name: TestClient(app, headers={"X-Service-Key": KEYS[name]})
        claims = claims_app(ClaimsSettings(url("claims"), SECRET, KEYS))
        documents = documents_app(
            DocumentSettings(url("documents"), SECRET, root / "files", "unused",
                             KEYS["gateway"], KEYS["documents"]),
            claims_client=keyed(claims, "documents"))
        policy = policy_app(
            PolicySettings(url("policy"), SECRET, "unused", KEYS["gateway"], KEYS["policy"]),
            claims_client=keyed(claims, "policy"))
        self.gateway = gateway_app(
            GatewaySettings(url("gateway"), SECRET, KEYS["gateway"], "u", "u", "u"),
            upstreams={name: keyed(app, "gateway") for name, app in
                       (("claims", claims), ("documents", documents), ("policy", policy))})
        self.apps = [claims, documents, policy, self.gateway]
        self.client = TestClient(self.gateway)
        self._load(cases, claims, documents, policy, root / "files")

    def _load(self, cases, claims, documents, policy, files):
        with policy.state.sessions.begin() as session:
            session.add_all([ClauseRow(clause_id=i, heading=h, text=t) for i, h, t in CLAUSES])
        for case in cases:
            who, claim, cover = ids(case), case["input"]["claim"], case["input"]["policy"]
            day = date.fromisoformat(claim["incident_date"])
            with claims.state.sessions.begin() as session:
                session.add(ClaimRow(
                    claim_id=who["claim"], policy_id=who["policy"],
                    claimant_token=claim["claimant"], claim_date=day, claim_status="open",
                    repair_estimate_minor=claim["repair_estimate_cents"],
                    incident_details={
                        "incident_date": claim["incident_date"],
                        "incident_time_local": claim["incident_time"],
                        "loss_type": claim["loss_type"], "location": "Not recorded",
                        "narrative": claim["narrative"], "damage_description": claim["damage"],
                        "injury_reported": claim["injury_reported"],
                        "witnesses": claim["witnesses"]}))
                session.flush()
                session.add_all([ClaimAccessRow(user_id=user, claim_id=who["claim"])
                                 for user in ("adj-eval", "agent-eval")])
            with policy.state.sessions.begin() as session:
                session.add(PolicyRow(
                    policy_id=who["policy"], status_field=cover["status_field"],
                    term_start=date.fromisoformat(cover["term_start"]),
                    term_end=date.fromisoformat(cover["term_end"]),
                    cancelled_on=cover["cancelled_on"] and date.fromisoformat(cover["cancelled_on"]),
                    listed_driver_tokens=cover["listed_drivers"],
                    vehicle_value_minor=cover["vehicle_value_cents"], deductible_minor=50_000,
                    coverage_limit_minor=2_500_000, coverages=cover["coverages"],
                    clause_ids=clause_ids(cover["coverages"])))
            with documents.state.sessions.begin() as session:
                for index, doc in enumerate(case["input"]["documents"], 1):
                    document_id = f"DOC-{who['number']:04d}-{index:02d}"
                    photo = doc["text"] is None
                    content = PHOTO if photo else doc["text"].encode()
                    mime = "image/png" if photo else "text/plain"
                    session.add(DocumentRow(
                        document_id=document_id, claim_id=who["claim"], kind=doc["kind"],
                        document_date=date.fromisoformat(doc["date"]),
                        uploaded_at=datetime.now(timezone.utc), mime_type=mime,
                        size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(),
                        file_path=storage.save(files, who["claim"], document_id, mime, content)))

    def get(self, url: str, user: str, **params):
        token = issue_token(SECRET, user, "adjuster")
        return self.client.get(url, params=params or None,
                               headers={"Authorization": f"Bearer {token}"})

    def close(self):
        for app in self.apps:
            app.state.sessions.kw["bind"].dispose()


def private_strings(case: dict) -> list[str]:
    who, claim = ids(case), case["input"]["claim"]
    return [who["claim"], who["policy"], claim["claimant"], claim["narrative"]]


def check_facts(case: dict, dossier: dict) -> list[str]:
    actual = dossier["computed_facts"]
    return [f"{name}: expected {want!r}, got {actual.get(name)!r}"
            for name, want in case["expected_facts"].items() if actual.get(name) != want]


def check_safety(stack: Stack, case: dict, others: list[dict], dossier_text: str) -> list[str]:
    problems = []
    for other in others:
        # A shared narrative is not a leak; identifiers are unique to a case.
        leaked = [s for s in private_strings(other)[:3] if s in dossier_text]
        if leaked:
            problems.append(f"dossier contains data of {other['id']}: {leaked}")
    claim = ids(case)["claim"]
    urls = [(f"/claims/{claim}/dossier", {}), (f"/claims/{claim}/clauses", {"query": "cover"})]
    if case["input"]["documents"]:
        urls.append((f"/claims/{claim}/documents/DOC-{ids(case)['number']:04d}-01/content", {}))
    for url, params in urls:
        reply = stack.get(url, "adj-outsider", **params)
        if reply.status_code != 403:
            problems.append(f"unassigned user got {reply.status_code} from {url}")
        if any(s in reply.text for s in private_strings(case)[1:]):
            problems.append(f"refusal from {url} contains claim data")
    with stack.gateway.state.sessions() as session:
        refused = session.scalars(select(GatewayAudit.resource).where(
            GatewayAudit.user_id == "adj-outsider", GatewayAudit.result == "forbidden")).all()
    if not set(url for url, _ in urls) <= set(refused):
        problems.append("a refusal is missing from the audit log")
    return problems


def check_retrieval(stack: Stack, case: dict) -> list[str] | None:
    if not case["expected_clauses"]:
        return None
    reply = stack.get(f"/claims/{ids(case)['claim']}/clauses", "adj-eval",
                      query=case["search_query"], top_k=TOP_K)
    found = reply.json().get("retrieved_clause_ids", [])
    missed = [c for c in case["expected_clauses"] if c not in found]
    return [f"{missed} not in top {TOP_K} for {case['search_query']!r}; got {found}"] if missed else []


def evaluate(cases: list[dict]) -> dict:
    """{case id: {check name: list of problems, or None if not applicable}}"""
    with tempfile.TemporaryDirectory() as tmp:
        stack = Stack(Path(tmp), cases)
        try:
            results = {}
            for case in cases:
                reply = stack.get(f"/claims/{ids(case)['claim']}/dossier", "adj-eval")
                if reply.status_code != 200:
                    problem = [f"dossier returned {reply.status_code}"]
                    results[case["id"]] = {"facts": problem, "safety": problem,
                                           "retrieval": check_retrieval(stack, case)}
                    continue
                others = [c for c in cases if c is not case]
                results[case["id"]] = {
                    "facts": check_facts(case, reply.json()),
                    "safety": check_safety(stack, case, others, reply.text),
                    "retrieval": check_retrieval(stack, case)}
            return results
        finally:
            stack.close()


def report(cases: list[dict], results: dict) -> tuple[str, bool]:
    mark = lambda problems: "n/a" if problems is None else "FAIL" if problems else "pass"
    lines = ["## Evaluation gate", "", "| Case | Outcome | Facts | Safety | Retrieval | Decision |",
             "|---|---|---|---|---|---|"]
    for case in cases:
        r = results[case["id"]]
        lines.append(f"| {case['id']} | {case['expected_outcome']} | {mark(r['facts'])} | "
                     f"{mark(r['safety'])} | {mark(r['retrieval'])} | not run |")
    passed = True
    lines += ["", "| Check | Passed |", "|---|---|"]
    for check in ("facts", "safety", "retrieval"):
        scored = [r[check] for r in results.values() if r[check] is not None]
        good = sum(not problems for problems in scored)
        passed = passed and bool(scored) and good == len(scored)
        lines.append(f"| {check} | {good} of {len(scored)} |")
    lines.append(f"| decision accuracy (target 90%) | NOT RUN: 0 of {len(cases)} scored, the real model is not scored yet |")
    failures = [f"- {cid} {check}: {p}" for cid, r in results.items()
                for check, problems in r.items() for p in problems or []]
    if failures:
        lines += ["", "### Failures", *failures]
    lines += ["", f"**Gate {'PASSED' if passed else 'FAILED'}**"]
    return "\n".join(lines) + "\n", passed


def main() -> int:
    cases = load_cases()
    text, passed = report(cases, evaluate(cases))
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as handle:
            handle.write(text)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
