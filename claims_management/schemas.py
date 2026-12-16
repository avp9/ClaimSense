"""API request and response models. Outcome and citation types mirror milestone2/contracts.py."""
from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DecisionOutcome(str, Enum):
    APPROVE = "approve"
    DENY = "deny"
    FLAG = "flag"
    ROUTE = "route"


class ClaimStatus(str, Enum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    DECIDED = "decided"
    CLOSED = "closed"


class IncidentDetails(Strict):
    incident_date: date
    incident_time_local: str | None = None
    loss_type: Literal["collision", "comprehensive", "theft", "glass", "weather", "other"]
    location: str
    narrative: str
    damage_description: str
    injury_reported: bool
    witnesses: int = Field(ge=0)


class HistoryEntry(Strict):
    occurred_at: datetime
    actor: str
    event: str


class AdjusterDecision(Strict):
    adjuster_id: str
    outcome: DecisionOutcome
    reasoning: str
    decided_at: datetime


class Citation(Strict):
    kind: Literal["clause", "document", "claim_field"]
    ref_id: str = Field(min_length=1, max_length=64)
    quote: str | None = Field(None, max_length=1000)


class AgentRecommendationIn(Strict):
    outcome: DecisionOutcome
    reasoning: str = Field(min_length=1, max_length=5000)
    citations: list[Citation] = Field(min_length=1, max_length=50)
    produced_by: Literal["model", "deterministic_fallback"]
    confidence: Literal["low", "medium", "high"]
    model_name: str | None = Field(None, max_length=64)  # None for the rules-only fallback
    trace_id: str | None = Field(None, max_length=64)  # LangSmith run ID, for replay and audit


class AgentRecommendation(AgentRecommendationIn):
    version: int
    written_by: str
    created_at: datetime


class Money(Strict):
    amount_minor: int = Field(ge=0)
    currency: Literal["USD"] = "USD"


class Claim(Strict):
    ClaimID: str
    PolicyID: str
    ClaimantToken: str
    RepairEstimate: Money | None
    ClaimDate: date
    IncidentDetails: IncidentDetails
    ClaimStatus: ClaimStatus
    ClaimHistory: list[HistoryEntry]
    AdjusterDecisions: list[AdjusterDecision]
    AgentRecommendedDecision: AgentRecommendation | None


class ClaimSummary(Strict):
    ClaimID: str
    ClaimDate: date
    ClaimStatus: ClaimStatus


class ClaimList(Strict):
    items: list[ClaimSummary]
    total: int
    limit: int
    offset: int
