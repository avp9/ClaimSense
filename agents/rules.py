"""Code that limits what a model may recommend, and the verdict used when it cannot.

These are business rules agreed for the capstone (D-015); confirm them with the client.
"""
import json
import re

from claims_management.schemas import AgentRecommendationIn, DecisionOutcome as O

from .state import NOTES, Draft


def allowed_outcomes(facts: dict) -> tuple[set[O], list[str]]:
    """Outcomes the computed facts permit, and why any were removed."""
    if not facts["in_force_on_incident_date"]:
        return {O.DENY}, [f"policy not in force ({facts['not_in_force_reason']})"]
    reasons = []
    if facts["possible_total_loss"]:
        reasons.append("possible total loss")
    if facts["missing_documents"]:
        reasons.append("missing documents: " + ", ".join(facts["missing_documents"]))
    if not facts["claimant_is_listed_driver"]:
        reasons.append("claimant is not a listed driver")
    return (set(O) - {O.APPROVE} if reasons else set(O)), reasons


def dollars(money: dict | None) -> str | None:
    """Models are given money already formatted: shown cents, they read them as dollars."""
    if money is None:
        return None
    whole, cents = divmod(money["amount_minor"], 100)
    return f"${whole:,}.{cents:02d} {money['currency']}"


def _squash(text: str) -> str:
    return " ".join(text.split())


def _shown(value) -> str:
    """A field as the model was shown it: true and null, not True and None."""
    return value if isinstance(value, str) else json.dumps(value)


def _citable(dossier: dict, clauses: list[dict]) -> dict[str, dict[str, str]]:
    """{kind: {ref_id: text a quote must come from}}"""
    claim = dossier["claim"]
    fields = {name: str(claim[name]) for name in ("PolicyID", "ClaimDate")}
    estimate = claim["RepairEstimate"]
    fields["RepairEstimate"] = str(dollars(estimate))
    fields |= {f"RepairEstimate.{k}": str(v) for k, v in (estimate or {}).items()}
    fields |= {f"IncidentDetails.{k}": _shown(v) for k, v in claim["IncidentDetails"].items()}
    fields |= {f"computed_facts.{k}": _shown(v) for k, v in dossier["computed_facts"].items()}
    return {"clause": {c["clause_id"]: c["text"] for c in clauses},
            "document": {d["document_id"]: d["untrusted_text"] or "" for d in dossier["documents"]},
            "claim_field": fields}


def exclusion_clause_ids(clause_ids: list[str]) -> list[str]:
    """The policy's clauses that take cover away. Search can miss them, so they are always read."""
    return [c for c in clause_ids
            if c.startswith("CLS-EXC-") or c in ("CLS-USE-003", "CLS-USE-004")]


def without_notes(draft: Draft) -> Draft:
    """Drop citations of other nodes' findings. Every other citation is still checked."""
    kept = [c for c in draft.citations if c.ref_id.split(".")[0] not in NOTES]
    return draft.model_copy(update={"citations": kept})


_OUT_OF_COVER = re.compile(r"outside (of )?the (policy|cover) (period|term)|"
                           r"(policy|cover) (was |is )?not in force|policy (had|has) (lapsed|expired)",
                           re.IGNORECASE)


def boundary_clause_id(dossier: dict) -> str | None:
    """A loss on the first or last day of cover is inside it, and the recommendation must say
    which clause makes it so."""
    policy, day = dossier["policy"], dossier["claim"]["IncidentDetails"]["incident_date"]
    in_force = dossier["computed_facts"]["in_force_on_incident_date"]
    return "CLS-PER-006" if in_force and day in (policy["term_start"], policy["term_end"]) else None


def required_period_clause(dossier: dict) -> str | None:
    return period_clause_id(dossier["computed_facts"]) or boundary_clause_id(dossier)


MIN_QUOTE = 12  # characters; a word or two proves nothing


def route_evidence_errors(draft: Draft, dossier: dict) -> list[str]:
    """A route must show its evidence as exact quotes. Existence of each quote is checked in
    validate; this checks there are enough of the right kind for the sign the model named."""
    quoted = {(c.kind, c.ref_id) for c in draft.citations
              if c.kind != "clause" and c.quote and len(_squash(c.quote)) >= MIN_QUOTE}
    kinds = {d["document_id"]: d["kind"] for d in dossier["documents"]}
    sign = draft.warning_sign
    if sign == "documents_contradict_account":
        ok, need = len(quoted) >= 2, "quotes from two different sources that conflict"
    elif sign == "injury_predates_incident":
        ok = any(kind == "document" and kinds.get(ref) == "medical_note" for kind, ref in quoted)
        need = "a quote from the medical note"
    elif sign == "repeated_claims":
        ok, need = ("claim_field", "IncidentDetails.narrative") in quoted, \
            "a quote from IncidentDetails.narrative"
    elif sign == "theft_keys_unaccounted":
        ok = bool(quoted) and dossier["claim"]["IncidentDetails"]["loss_type"] == "theft"
        need = "a quote about the keys, on a theft claim"
    else:  # document_predates_incident is checked against computed facts
        return []
    return [] if ok else [f"'{sign}' needs {need}, each at least {MIN_QUOTE} characters and "
                          f"copied exactly; if you cannot supply them, choose another outcome"]


def needs_check(draft: Draft) -> bool:
    return draft.outcome == O.ROUTE and draft.warning_sign == "documents_contradict_account"


def passages_to_check(draft: Draft, dossier: dict) -> list[dict]:
    """The quoted passages behind a claimed contradiction, with where each came from and nothing else."""
    kinds = {d["document_id"]: d["kind"] for d in dossier["documents"]}
    passages = []
    for c in draft.citations:
        if c.kind == "clause" or not c.quote or len(_squash(c.quote)) < MIN_QUOTE:
            continue
        source = (f"{kinds.get(c.ref_id, 'document').replace('_', ' ')}" if c.kind == "document"
                  else "the claimant's own account" if c.ref_id == "IncidentDetails.narrative"
                  else f"claim record field {c.ref_id}")
        passages.append({"source": source, "quote": c.quote})
    return passages


def validate(draft: Draft, dossier: dict, clauses: list[dict]) -> list[str]:
    """Empty list means the draft may be used."""
    errors = []
    allowed, reasons = allowed_outcomes(dossier["computed_facts"])
    if draft.outcome not in allowed:
        errors.append(f"outcome '{draft.outcome.value}' is not allowed: {'; '.join(reasons)}. "
                      f"Allowed: {', '.join(sorted(o.value for o in allowed))}")
    citable = _citable(dossier, clauses)
    for citation in draft.citations:
        source = citable[citation.kind].get(citation.ref_id)
        if source is None:
            errors.append(f"cited {citation.kind} '{citation.ref_id}' was not retrieved or does not exist")
        elif citation.quote and _squash(citation.quote) not in _squash(source):
            errors.append(f"quote does not appear in {citation.kind} '{citation.ref_id}'")
    if draft.outcome in (O.APPROVE, O.DENY) and not any(c.kind == "clause" for c in draft.citations):
        errors.append(f"'{draft.outcome.value}' must cite at least one policy clause")
    required = period_clause_id(dossier["computed_facts"])
    if required in citable["clause"] and not any(c.ref_id == required for c in draft.citations):
        errors.append(f"a loss outside the policy period must cite {required}")
    boundary = boundary_clause_id(dossier)
    if (boundary in citable["clause"] and draft.outcome == O.APPROVE
            and not any(c.ref_id == boundary for c in draft.citations)):
        errors.append(f"the loss is on the first or last day of cover, which is inside it: "
                      f"an approval must cite {boundary}")
    if draft.outcome == O.ROUTE:
        if draft.warning_sign is None:
            errors.append("'route' must name one listed warning sign in warning_sign; "
                          "if none applies, choose another outcome")
        elif (draft.warning_sign == "document_predates_incident"
              and not dossier["computed_facts"]["documents_dated_before_incident"]):
            errors.append("no document is dated before the incident (computed_facts)")
        errors += route_evidence_errors(draft, dossier)
    # Dates are decided by code: a model may not invent a loss outside the policy period.
    if dossier["computed_facts"]["in_force_on_incident_date"] and _OUT_OF_COVER.search(draft.reasoning):
        errors.append("the policy was in force on the incident date (computed_facts): "
                      "do not reason that the loss falls outside the policy period")
    return errors


def period_clause_id(facts: dict) -> str | None:
    if facts["in_force_on_incident_date"]:
        return None
    return "CLS-PER-004" if facts["not_in_force_reason"] == "cancelled" else "CLS-PER-006"


def fallback(dossier: dict, clauses: list[dict], why: str) -> AgentRecommendationIn:
    """Rules only. Deliberately cautious: it never approves and never routes."""
    facts = dossier["computed_facts"]
    _, reasons = allowed_outcomes(facts)
    clause_id = period_clause_id(facts)
    cites_clause = clause_id and any(c["clause_id"] == clause_id for c in clauses)
    citation = ({"kind": "clause", "ref_id": clause_id} if cites_clause else
                {"kind": "claim_field", "ref_id": "IncidentDetails.incident_date"})
    denied = not facts["in_force_on_incident_date"]
    detail = "; ".join(reasons) if reasons else "no rule decides this claim"
    return AgentRecommendationIn(
        outcome=O.DENY if denied else O.FLAG,
        reasoning=f"Rules only, no model judgment ({why}). {detail}. "
                  + ("Confirm the policy dates." if denied else "An adjuster must review it."),
        citations=[citation], produced_by="deterministic_fallback",
        confidence="high" if denied else "low")
