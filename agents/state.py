"""Typed state passed between nodes, and the shape of each model node's answer."""
import operator
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

from claims_management.schemas import (AgentRecommendationIn, Citation, DecisionOutcome,
                                       Strict)

SearchQuestion = Annotated[str, Field(min_length=2, max_length=500)]


# What earlier nodes concluded. The drafter reads these but they are not evidence.
NOTES = ("reading", "coverage_finding", "risk_finding")


class Reading(Strict):
    summary: str
    contradictions: list[str] = []
    suspicious_text: list[str] = []  # instructions found inside claim text or documents
    search_questions: list[SearchQuestion] = Field(min_length=1, max_length=5)


class CoverageFinding(Strict):
    verdict: Literal["covered", "excluded", "unclear"]
    explanation: str
    clause_ids: list[str] = []


class RiskFinding(Strict):
    fraud_signals: list[str] = []
    injury_concerns: list[str] = []
    evidence: list[str] = []  # document IDs or claim fields


class Check(Strict):
    """An independent second look at whether quoted passages conflict."""
    conflict: Literal["yes", "no"]
    reason: str = Field(max_length=500)


class Draft(Strict):
    """What the drafter may decide. It cannot say who produced it: code does."""
    outcome: DecisionOutcome
    reasoning: str = Field(min_length=1, max_length=5000)
    citations: list[Citation] = Field(min_length=1, max_length=50)
    confidence: Literal["low", "medium", "high"]
    # Which listed fraud warning sign justifies "route". Checked in code; not saved with the claim.
    warning_sign: Literal["documents_contradict_account", "document_predates_incident",
                          "injury_predates_incident", "repeated_claims",
                          "theft_keys_unaccounted"] | None = None

    @field_validator("citations", mode="before")
    @classmethod
    def tidy_labels(cls, citations):
        """Models sometimes use the name of a part of their input as the citation kind.
        Notes from other nodes are not evidence and are dropped; computed facts are claim
        fields. Whatever is left is still checked against the sources."""
        if not isinstance(citations, list):
            return citations
        kept = []
        for c in citations:
            if isinstance(c, dict):
                kind, ref = c.get("kind"), str(c.get("ref_id", ""))
                if kind in NOTES:
                    continue
                if kind == "computed_facts":
                    ref = ref if ref.startswith("computed_facts.") else f"computed_facts.{ref}"
                    c = {**c, "kind": "claim_field", "ref_id": ref}
            kept.append(c)
        return kept


class GraphState(BaseModel):
    claim_id: str
    save: bool = True
    trace_id: str | None = None
    dossier: dict | None = None
    reading: Reading | None = None
    clauses: list[dict] = []
    coverage_finding: CoverageFinding | None = None
    risk_finding: RiskFinding | None = None
    draft: Draft | None = None
    check: Check | None = None
    draft_attempts: int = 0
    errors: list[str] = []  # why the latest draft was rejected
    model_failed: str | None = None
    recommendation: AgentRecommendationIn | None = None
    saved: dict | None = None
    path: Annotated[list[str], operator.add] = []  # nodes visited, in order
