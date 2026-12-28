"""The pipeline.

load_dossier → reader → retrieve_clauses → coverage → risk → drafter → validate → [check] → save_draft
A route on a claimed contradiction also goes through `check`, a second look at the quoted passages.
Any model failure, or two rejected drafts, goes to `fallback` instead.
"""
import hashlib
import json

from langgraph.graph import END, START, StateGraph

from claims_management.schemas import AgentRecommendationIn

from . import rules
from .gateway_client import GatewayClient
from .model import Model
from .state import Check, CoverageFinding, Draft, GraphState, Reading, RiskFinding

MODEL_TRIES = 2  # per model call
DRAFT_TRIES = 2  # drafts the validator will look at


def model_context(state: GraphState) -> dict:
    """Only what a judgment needs. No claimant token, history, past decisions or earlier drafts,
    so a model cannot simply repeat what someone decided before."""
    claim = state.dossier["claim"]
    return {
        "claim": {"ClaimDate": claim["ClaimDate"], "IncidentDetails": claim["IncidentDetails"],
                  "RepairEstimate": rules.dollars(claim["RepairEstimate"])},
        "documents": [{k: d[k] for k in ("document_id", "kind", "document_date", "untrusted_text")}
                      for d in state.dossier["documents"]],
        "computed_facts": state.dossier["computed_facts"],
        "coverages": state.dossier["policy"]["coverages"],
        "clauses": state.clauses,
    }


def build_graph(model: Model, gateway: GatewayClient):
    def model_node(name: str, task: str, output: type, field: str, extra=lambda state: {}):
        def node(state: GraphState) -> dict:
            problem = None
            for _ in range(MODEL_TRIES):
                try:
                    answer = model.generate(task, output, {**model_context(state), **extra(state)})
                    # Validate even if the model client claims to have done so.
                    answer = output.model_validate(answer.model_dump())
                    return {field: answer, "path": [name]}
                except Exception as error:  # any model fault ends in the fallback
                    problem = f"{name} model failed: {type(error).__name__}"
            return {"model_failed": problem, "path": [name]}
        return node

    def load_dossier(state):
        return {"dossier": gateway.dossier(state.claim_id), "path": ["load_dossier"]}

    def retrieve_clauses(state):
        found = {}
        for question in state.reading.search_questions:
            for hit in gateway.search(state.claim_id, question):
                found[hit["clause_id"]] = {k: hit[k] for k in ("clause_id", "heading", "text")}
        # Code knows which clauses must be read whatever the search returns.
        required = rules.exclusion_clause_ids(state.dossier["policy"]["clause_ids"])
        period = rules.required_period_clause(state.dossier)
        for clause_id in required + ([period] if period else []):
            if clause_id not in found:
                clause = gateway.clause(state.claim_id, clause_id)
                if clause:
                    found[clause_id] = clause
        return {"clauses": list(found.values()), "path": ["retrieve_clauses"]}

    def drafter_extra(state):
        allowed, reasons = rules.allowed_outcomes(state.dossier["computed_facts"])
        return {"reading": state.reading.model_dump(),
                "coverage_finding": state.coverage_finding.model_dump(),
                "risk_finding": state.risk_finding.model_dump(),
                "allowed_outcomes": sorted(o.value for o in allowed),
                "outcome_limits": reasons,
                "rejected_because": state.errors}

    draft_node = model_node("drafter", "drafter", Draft, "draft", drafter_extra)

    def drafter(state):
        return {**draft_node(state), "draft_attempts": state.draft_attempts + 1}

    def validate(state):
        draft = rules.without_notes(state.draft)
        errors = (rules.validate(draft, state.dossier, state.clauses) if draft.citations
                  else ["cite at least one clause, document or claim field"])
        update = {"errors": errors, "path": ["validate"]}
        if not errors:
            update["recommendation"] = AgentRecommendationIn(
                **draft.model_dump(exclude={"warning_sign"}), produced_by="model",
                model_name=model.name, trace_id=state.trace_id)
        return update

    def check(state):
        """A second model sees only the quoted passages. If it finds no conflict the draft goes back."""
        draft = rules.without_notes(state.draft)
        context = {"incident_date": state.dossier["claim"]["IncidentDetails"]["incident_date"],
                   "passages": rules.passages_to_check(draft, state.dossier)}
        for _ in range(MODEL_TRIES):
            try:
                answer = Check.model_validate(model.generate("checker", Check, context).model_dump())
                break
            except Exception as error:
                problem = f"checker model failed: {type(error).__name__}"
        else:
            return {"model_failed": problem, "path": ["check"]}
        update = {"check": answer, "path": ["check"]}
        if answer.conflict == "no":
            update["errors"] = ["an independent check found that the quoted passages do not conflict "
                                f"({answer.reason}); choose another outcome unless a different, real "
                                "conflict supports routing"]
        return update

    def fallback(state):
        why = state.model_failed or "model drafts failed validation"
        clauses = state.clauses
        required = rules.period_clause_id(state.dossier["computed_facts"])
        if required and not any(c["clause_id"] == required for c in clauses):
            clause = gateway.clause(state.claim_id, required)  # the model may have failed first
            clauses = clauses + [clause] if clause else clauses
        verdict = rules.fallback(state.dossier, clauses, why)
        return {"recommendation": verdict.model_copy(update={"trace_id": state.trace_id}),
                "clauses": clauses, "path": ["fallback"]}

    def save_draft(state):
        if not state.save:
            return {"path": ["save_draft (skipped)"]}
        body = state.recommendation.model_dump(mode="json")
        previous = (state.dossier["claim"]["AgentRecommendedDecision"] or {}).get("version", 0)
        # Same run retried: same key, no second write. A later run sees a newer version.
        key = hashlib.sha256(json.dumps([state.claim_id, previous, body],
                                        sort_keys=True).encode()).hexdigest()
        return {"saved": gateway.save_recommendation(state.claim_id, body, key),
                "path": ["save_draft"]}

    def unless_failed(next_node):
        return (lambda state: "fallback" if state.model_failed else next_node), [next_node, "fallback"]

    def after_validate(state):
        if not state.errors:
            return "check" if rules.needs_check(rules.without_notes(state.draft)) else "save_draft"
        return "drafter" if state.draft_attempts < DRAFT_TRIES else "fallback"

    def after_check(state):
        if state.model_failed:
            return "fallback"
        if not state.errors:
            return "save_draft"
        return "drafter" if state.draft_attempts < DRAFT_TRIES else "fallback"

    graph = StateGraph(GraphState)
    graph.add_node("load_dossier", load_dossier)
    graph.add_node("reader", model_node("reader", "reader", Reading, "reading"))
    graph.add_node("retrieve_clauses", retrieve_clauses)
    graph.add_node("coverage", model_node("coverage", "coverage", CoverageFinding, "coverage_finding"))
    graph.add_node("risk", model_node("risk", "risk", RiskFinding, "risk_finding"))
    graph.add_node("drafter", drafter)
    graph.add_node("validate", validate)
    graph.add_node("check", check)
    graph.add_node("fallback", fallback)
    graph.add_node("save_draft", save_draft)

    graph.add_edge(START, "load_dossier")
    graph.add_edge("load_dossier", "reader")
    graph.add_conditional_edges("reader", *unless_failed("retrieve_clauses"))
    graph.add_edge("retrieve_clauses", "coverage")
    graph.add_conditional_edges("coverage", *unless_failed("risk"))
    graph.add_conditional_edges("risk", *unless_failed("drafter"))
    graph.add_conditional_edges("drafter", *unless_failed("validate"))
    graph.add_conditional_edges("validate", after_validate, ["check", "save_draft", "drafter", "fallback"])
    graph.add_conditional_edges("check", after_check, ["save_draft", "drafter", "fallback"])
    graph.add_edge("fallback", "save_draft")
    graph.add_edge("save_draft", END)
    return graph.compile()
