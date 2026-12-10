"""The model interface, and a stand-in used until a real model is connected.

A model gets text and returns a typed answer. It is given no tools and no network access.
"""
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class Model(Protocol):
    def generate(self, task: str, output: type[T], context: dict) -> T:
        """task is "reader", "coverage", "risk" or "drafter"."""


class FakeModel:
    """No AI. Fixed answers so the graph can be run and tested without a key."""

    def generate(self, task, output, context):
        facts = context["computed_facts"]
        incident = context["claim"]["IncidentDetails"]
        if task == "reader":
            return output(summary="FAKE MODEL: nothing was read.",
                          search_questions=[f"{incident['loss_type']} "
                                            f"{incident['damage_description']}"[:500]])
        if task == "coverage":
            return output(verdict="unclear", explanation="FAKE MODEL: wording not interpreted.")
        if task == "risk":
            return output()
        ids = [c["clause_id"] for c in context["clauses"]]
        period = {"CLS-PER-004", "CLS-PER-006"}  # cite the period clause for a lapsed policy
        wanted = [i for i in ids if i in period] if not facts["in_force_on_incident_date"] else []
        first = (wanted or ids or [None])[0]
        citation = ({"kind": "clause", "ref_id": first} if first else
                    {"kind": "claim_field", "ref_id": "IncidentDetails.incident_date"})
        return output(outcome="flag" if facts["in_force_on_incident_date"] else "deny",
                      reasoning="FAKE MODEL (no AI was used): placeholder recommendation.",
                      citations=[citation], confidence="low")
