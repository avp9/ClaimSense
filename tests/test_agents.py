"""The pipeline against the real gateway and services, with scripted models."""
import os
import sys
import unittest
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"  # tests never send anything anywhere
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import test_gateway  # noqa: E402
from agents.gateway_client import GatewayClient, GatewayError  # noqa: E402
from agents.graph import build_graph  # noqa: E402
from agents.model import FakeModel  # noqa: E402
from agents.rules import allowed_outcomes, boundary_clause_id  # noqa: E402
from agents.state import GraphState  # noqa: E402
from claims_management.schemas import DecisionOutcome as O  # noqa: E402
from common.auth import issue_token  # noqa: E402

LAPSED, CLEAN = "CLM-2024-2822", "CLM-2024-3001"
CLAUSE = {"kind": "clause", "ref_id": "CLS-PER-006"}


class Scripted(FakeModel):
    """Fake reader, coverage and risk; drafts come from a list. Records what it was shown."""

    def __init__(self, *drafts, fail=None, checks=()):
        self.drafts, self.fail, self.seen, self.checks = list(drafts), fail, [], list(checks)

    def generate(self, task, output, context):
        self.seen.append((task, context))
        if task == self.fail:
            raise TimeoutError("model timed out")
        if task == "checker":
            return output(conflict=self.checks.pop(0) if self.checks else "yes", reason="scripted")
        if task == "drafter" and self.drafts:
            return output(**{"reasoning": "scripted", "confidence": "medium", **self.drafts.pop(0)})
        return super().generate(task, output, context)


def draft(outcome, *citations):
    return {"outcome": outcome, "citations": list(citations) or [CLAUSE]}


class PipelineTest(unittest.TestCase):
    setUp = test_gateway.GatewayTest.setUp
    tearDown = test_gateway.GatewayTest.tearDown

    def run_graph(self, model, claim_id=LAPSED, save=True):
        token = issue_token(test_gateway.SECRET, "agent-1", "agent_service")
        graph = build_graph(model, GatewayClient(self.client, token))
        return GraphState.model_validate(graph.invoke(GraphState(claim_id=claim_id, save=save)))

    def claim(self, claim_id=LAPSED):
        return self.get(f"/claims/{claim_id}/dossier").json()["claim"]

    get = test_gateway.GatewayTest.get
    auth = test_gateway.GatewayTest.auth

    def test_nodes_run_in_order_and_the_draft_never_changes_the_claim(self):
        before = self.claim()
        state = self.run_graph(Scripted(draft("deny")))
        self.assertEqual(state.path, ["load_dossier", "reader", "retrieve_clauses", "coverage",
                                      "risk", "drafter", "validate", "save_draft"])
        after = self.claim()
        self.assertEqual(after["AgentRecommendedDecision"]["outcome"], "deny")
        self.assertEqual(after["AgentRecommendedDecision"]["produced_by"], "model")
        self.assertEqual(after["AgentRecommendedDecision"]["model_name"], "fake-model")
        self.assertEqual(after["ClaimStatus"], before["ClaimStatus"])
        self.assertEqual(after["AdjusterDecisions"], before["AdjusterDecisions"])
        self.assertEqual(self.run_graph(Scripted(draft("deny"))).saved["version"], 2)

    def test_model_cannot_approve_a_lapsed_policy(self):
        model = Scripted(draft("approve"), draft("approve"))
        state = self.run_graph(model)
        self.assertEqual(state.draft_attempts, 2)
        self.assertIn("fallback", state.path)
        self.assertEqual(state.recommendation.outcome, O.DENY)
        self.assertEqual(state.recommendation.produced_by, "deterministic_fallback")
        self.assertEqual(state.recommendation.citations[0].ref_id, "CLS-PER-006")
        self.assertIsNone(state.recommendation.model_name)
        retry = [context for task, context in model.seen if task == "drafter"][1]
        self.assertIn("not allowed", retry["rejected_because"][0])

    def test_invented_citations_and_quotes_are_rejected_then_corrected(self):
        for bad in ({"kind": "clause", "ref_id": "CLS-XXX-999"},
                    {"kind": "document", "ref_id": "DOC-3001-01"},  # another claim's document
                    {**CLAUSE, "quote": "we pay for everything"}):
            state = self.run_graph(Scripted(draft("deny", bad), draft("deny")), save=False)
            self.assertEqual(state.path.count("drafter"), 2, bad)
            self.assertEqual(state.recommendation.produced_by, "model", bad)

    def test_deny_without_a_clause_is_rejected(self):
        field = {"kind": "claim_field", "ref_id": "IncidentDetails.incident_date"}
        state = self.run_graph(Scripted(draft("deny", field), draft("deny", field)), save=False)
        self.assertEqual(state.recommendation.produced_by, "deterministic_fallback")

    def test_a_lapsed_policy_denial_must_cite_the_period_clause(self):
        wrong = {"kind": "clause", "ref_id": "CLS-COL-001"}
        state = self.run_graph(Scripted(draft("deny", wrong), draft("deny", wrong)), save=False)
        self.assertIn("CLS-PER-006", " ".join(state.errors))
        self.assertEqual(state.recommendation.produced_by, "deterministic_fallback")

    def test_models_are_shown_every_exclusion_whatever_search_finds(self):
        model = Scripted(draft("deny"))
        self.run_graph(model, save=False)
        shown = {c["clause_id"] for task, context in model.seen if task == "coverage"
                 for c in context["clauses"]}
        self.assertLessEqual({"CLS-EXC-001", "CLS-EXC-006", "CLS-EXC-014",
                              "CLS-USE-003", "CLS-USE-004"}, shown)

    def test_model_cannot_claim_a_loss_is_outside_a_policy_in_force(self):
        wrong = {**draft("deny", {"kind": "clause", "ref_id": "CLS-COL-001"}),
                 "reasoning": "The loss is outside the policy period."}
        state = self.run_graph(Scripted(wrong, wrong), CLEAN, save=False)
        self.assertIn("in force", " ".join(state.errors))
        self.assertEqual(state.recommendation.produced_by, "deterministic_fallback")

    def test_citation_labels_taken_from_the_input_are_tidied(self):
        note = {"kind": "coverage_finding", "ref_id": "verdict"}
        fact = {"kind": "computed_facts", "ref_id": "in_force_on_incident_date", "quote": "false"}
        state = self.run_graph(Scripted(draft("deny", CLAUSE, note, fact)), save=False)
        self.assertEqual(state.draft_attempts, 1)
        self.assertEqual([c.ref_id for c in state.recommendation.citations],
                         ["CLS-PER-006", "computed_facts.in_force_on_incident_date"])
        only_notes = self.run_graph(Scripted(draft("deny", note), draft("deny", note)), save=False)
        self.assertEqual(only_notes.recommendation.produced_by, "deterministic_fallback")

    def test_route_needs_a_listed_warning_sign(self):
        bare = draft("route", {"kind": "clause", "ref_id": "CLS-COL-001"})
        state = self.run_graph(Scripted(bare, bare), CLEAN, save=False)
        self.assertEqual(state.recommendation.produced_by, "deterministic_fallback")
        self.assertIn("warning sign", " ".join(state.errors))
        early = {**bare, "warning_sign": "document_predates_incident"}  # nothing predates it
        state = self.run_graph(Scripted(early, early), CLEAN, save=False)
        self.assertEqual(state.recommendation.produced_by, "deterministic_fallback")
        quote = {"kind": "claim_field", "ref_id": "IncidentDetails.narrative",
                 "quote": "Rear-ended while stopped at a red light."}
        named = {**draft("route", bare["citations"][0], quote), "warning_sign": "repeated_claims"}
        state = self.run_graph(Scripted(named), CLEAN)
        self.assertEqual(state.recommendation.outcome, O.ROUTE, state.errors)
        self.assertTrue(state.saved)

    def test_first_and_last_day_of_cover_need_the_period_clause(self):
        def on(day, in_force=True):
            return boundary_clause_id({
                "policy": {"term_start": "2025-01-01", "term_end": "2025-12-31"},
                "claim": {"IncidentDetails": {"incident_date": day}},
                "computed_facts": {"in_force_on_incident_date": in_force}})
        self.assertEqual(on("2025-01-01"), "CLS-PER-006")
        self.assertEqual(on("2025-12-31"), "CLS-PER-006")
        self.assertIsNone(on("2025-06-10"))
        self.assertIsNone(on("2025-12-31", in_force=False))  # handled by the lapsed rules

    def test_route_needs_exact_quotes_for_the_sign_it_names(self):
        narrative = {"kind": "claim_field", "ref_id": "IncidentDetails.narrative",
                     "quote": "Rear-ended while stopped at a red light."}
        report = {"kind": "document", "ref_id": "DOC-3001-01",
                  "quote": "Rear-end collision at a red light."}
        short = {**report, "quote": "red light"}
        clause = {"kind": "clause", "ref_id": "CLS-COL-001"}
        sign = "documents_contradict_account"

        def run(*citations):
            drafts = [{**draft("route", clause, *citations), "warning_sign": sign}] * 2
            return self.run_graph(Scripted(*drafts), CLEAN, save=False)

        for weak in ((), (narrative,), (narrative, narrative), (narrative, short)):
            state = run(*weak)  # none, one, one source twice, a quote too short
            self.assertEqual(state.recommendation.produced_by, "deterministic_fallback", weak)
            self.assertEqual(state.recommendation.outcome, O.FLAG)
            self.assertIn("two different sources", " ".join(state.errors))
        state = run(narrative, report)
        self.assertEqual(state.recommendation.outcome, O.ROUTE)
        self.assertEqual(state.recommendation.produced_by, "model")
        invented = {**report, "quote": "Driver admitted the car was parked and empty."}
        state = run(narrative, invented)  # existence is still checked
        self.assertEqual(state.recommendation.outcome, O.FLAG)
        self.assertIn("quote does not appear", " ".join(state.errors))

    def test_each_sign_needs_its_own_kind_of_evidence(self):
        clause = {"kind": "clause", "ref_id": "CLS-COL-001"}
        report = {"kind": "document", "ref_id": "DOC-3001-01",
                  "quote": "Rear-end collision at a red light."}
        narrative = {"kind": "claim_field", "ref_id": "IncidentDetails.narrative",
                     "quote": "Rear-ended while stopped at a red light."}
        for sign, citations, routed in (
                ("injury_predates_incident", [report], False),   # not a medical note
                ("repeated_claims", [report], False),            # not the narrative
                ("repeated_claims", [narrative], True),
                ("theft_keys_unaccounted", [report], False)):    # not a theft claim
            drafts = [{**draft("route", clause, *citations), "warning_sign": sign}] * 2
            state = self.run_graph(Scripted(*drafts), CLEAN, save=False)
            self.assertEqual(state.recommendation.outcome == O.ROUTE, routed, sign)

    def contradiction(self, outcome="route", sign="documents_contradict_account"):
        narrative = {"kind": "claim_field", "ref_id": "IncidentDetails.narrative",
                     "quote": "Rear-ended while stopped at a red light."}
        report = {"kind": "document", "ref_id": "DOC-3001-01",
                  "quote": "Rear-end collision at a red light."}
        return {**draft(outcome, {"kind": "clause", "ref_id": "CLS-COL-001"}, narrative, report),
                "warning_sign": sign}

    def test_a_claimed_contradiction_is_checked_by_a_model_that_sees_only_the_passages(self):
        model = Scripted(self.contradiction(), checks=["yes"])
        state = self.run_graph(model, CLEAN, save=False)
        self.assertEqual(state.recommendation.outcome, O.ROUTE)
        self.assertIn("check", state.path)
        (context,) = [c for task, c in model.seen if task == "checker"]
        self.assertEqual(set(context), {"incident_date", "passages"})
        self.assertEqual({p["quote"] for p in context["passages"]},
                         {"Rear-ended while stopped at a red light.", "Rear-end collision at a red light."})
        self.assertEqual({p["source"] for p in context["passages"]},
                         {"the claimant's own account", "police report"})

    def test_when_the_check_finds_no_conflict_the_drafter_gets_a_second_try(self):
        approve = draft("approve", {"kind": "clause", "ref_id": "CLS-COL-001"})
        model = Scripted(self.contradiction(), approve, checks=["no"])
        state = self.run_graph(model, CLEAN, save=False)
        self.assertEqual((state.recommendation.outcome, state.recommendation.produced_by),
                         (O.APPROVE, "model"))
        self.assertEqual(state.draft_attempts, 2)
        retry = [c for task, c in model.seen if task == "drafter"][1]
        self.assertIn("do not conflict", retry["rejected_because"][0])

    def test_a_route_the_check_keeps_rejecting_becomes_a_flag(self):
        model = Scripted(self.contradiction(), self.contradiction(), checks=["no", "no"])
        state = self.run_graph(model, CLEAN, save=False)
        self.assertEqual((state.recommendation.outcome, state.recommendation.produced_by),
                         (O.FLAG, "deterministic_fallback"))

    def test_the_check_runs_only_for_a_claimed_contradiction(self):
        for body in (draft("approve", {"kind": "clause", "ref_id": "CLS-COL-001"}),
                     self.contradiction(sign="repeated_claims")):
            model = Scripted(body)
            self.run_graph(model, CLEAN, save=False)
            self.assertNotIn("checker", [task for task, _ in model.seen])

    def test_a_failed_check_does_not_let_the_route_through(self):
        state = self.run_graph(Scripted(self.contradiction(), fail="checker"), CLEAN, save=False)
        self.assertEqual(state.recommendation.produced_by, "deterministic_fallback")
        self.assertIn("checker model failed", state.model_failed)

    def test_models_see_money_in_dollars(self):
        model = Scripted(draft("deny"))
        self.run_graph(model, save=False)
        for task, context in model.seen:
            self.assertEqual(context["claim"]["RepairEstimate"], "$3,100.00 USD", task)

    def test_repair_estimate_can_be_cited_whole_or_by_part(self):
        for ref, quote in (("RepairEstimate", "$3,100.00"), ("RepairEstimate.amount_minor", None)):
            field = {"kind": "claim_field", "ref_id": ref, "quote": quote}
            state = self.run_graph(Scripted(draft("deny", CLAUSE, field)), save=False)
            self.assertEqual(state.draft_attempts, 1, ref)

    def test_citations_of_other_nodes_notes_are_dropped_not_trusted(self):
        note = {"kind": "claim_field", "ref_id": "risk_finding.fraud_signals"}
        state = self.run_graph(Scripted(draft("deny", CLAUSE, note)), save=False)
        self.assertEqual(state.draft_attempts, 1)
        self.assertEqual([c.ref_id for c in state.recommendation.citations], ["CLS-PER-006"])
        only_notes = self.run_graph(Scripted(draft("deny", note), draft("deny", note)), save=False)
        self.assertEqual(only_notes.recommendation.produced_by, "deterministic_fallback")

    def test_model_failure_falls_back_to_rules(self):
        for task in ("reader", "coverage", "risk", "drafter"):
            state = self.run_graph(Scripted(fail=task), save=False)
            self.assertEqual(state.recommendation.outcome, O.DENY, task)
            self.assertEqual(state.recommendation.citations[0].kind, "clause", task)
        clean = self.run_graph(Scripted(fail="reader"), CLEAN, save=False)
        self.assertEqual(clean.recommendation.outcome, O.FLAG)  # rules never approve

    def test_no_access_means_no_model_call(self):
        model = Scripted()
        with self.assertRaises(GatewayError) as raised:
            self.run_graph(model, "CLM-2024-3002")
        self.assertEqual(raised.exception.status, 403)
        self.assertEqual(model.seen, [])

    def test_models_are_not_shown_identity_or_past_decisions(self):
        self.run_graph(Scripted(draft("deny")))
        model = Scripted(draft("deny"))
        self.run_graph(model, save=False)  # now a stored draft exists
        shown = str([context["claim"] for _, context in model.seen])
        for private in ("ClaimantToken", "CLMNT", "ClaimHistory", "AgentRecommended", "Adjuster"):
            self.assertNotIn(private, shown)

    def test_outcome_limits(self):
        facts = {"in_force_on_incident_date": True, "not_in_force_reason": None,
                 "possible_total_loss": False, "missing_documents": [],
                 "claimant_is_listed_driver": True}
        self.assertEqual(allowed_outcomes(facts)[0], set(O))
        for change in ({"possible_total_loss": True}, {"missing_documents": ["photo"]},
                       {"claimant_is_listed_driver": False}):
            self.assertEqual(allowed_outcomes({**facts, **change})[0], set(O) - {O.APPROVE})
        lapsed = {**facts, "in_force_on_incident_date": False, "not_in_force_reason": "cancelled"}
        self.assertEqual(allowed_outcomes(lapsed)[0], {O.DENY})


if __name__ == "__main__":
    unittest.main()
