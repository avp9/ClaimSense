"""Typed state passed between nodes, and the shape of each model node's answer."""
import operator
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from claims_management.schemas import (AgentRecommendationIn, Citation, DecisionOutcome,
                                       Strict)

SearchQuestion = Annotated[str, Field(min_length=2, max_length=500)]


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


class Draft(Strict):
    """What the drafter may decide. It cannot say who produced it: code does."""
    outcome: DecisionOutcome
    reasoning: str = Field(min_length=1, max_length=5000)
    citations: list[Citation] = Field(min_length=1, max_length=50)
    confidence: Literal["low", "medium", "high"]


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
    draft_attempts: int = 0
    errors: list[str] = []  # why the latest draft was rejected
    model_failed: str | None = None
    recommendation: AgentRecommendationIn | None = None
    saved: dict | None = None
    path: Annotated[list[str], operator.add] = []  # nodes visited, in order
