"""API response models. Names follow milestone2/contracts.py."""
from datetime import date
from typing import Literal

from pydantic import BaseModel


class Money(BaseModel):
    amount_minor: int
    currency: Literal["USD"] = "USD"


class Policy(BaseModel):
    policy_id: str
    status_field: Literal["Active", "Lapsed", "Cancelled", "Expired"]
    term_start: date
    term_end: date
    cancelled_on: date | None
    listed_driver_tokens: list[str]
    vehicle_value: Money
    deductible: Money
    coverage_limit: Money
    coverages: list[str]
    clause_ids: list[str]


class PolicyForClaim(BaseModel):
    claim_id: str
    policy: Policy
    incident_date: date
    in_force_on_incident_date: bool
    not_in_force_reason: Literal["before_term", "after_term", "cancelled"] | None


class Clause(BaseModel):
    clause_id: str
    heading: str
    text: str


class ClauseHit(Clause):
    score: float


class ClauseSearch(BaseModel):
    claim_id: str
    policy_id: str
    hits: list[ClauseHit]
    retrieved_clause_ids: list[str]
