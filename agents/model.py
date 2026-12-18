"""The model interface, the OpenAI model, and a fake one for tests.

A model gets text and returns a typed answer. It is given no tools and no network access.
"""
import json
from typing import Protocol, TypeVar

from pydantic import BaseModel

from .prompts import system_prompt

T = TypeVar("T", bound=BaseModel)


class Model(Protocol):
    name: str  # stored with each recommendation

    def generate(self, task: str, output: type[T], context: dict) -> T:
        """task is "reader", "coverage", "risk" or "drafter"."""


class OpenAIModel:
    """One call, one typed answer. No tools are offered to the model."""

    def __init__(self, name: str = "gpt-4o-mini", **options):
        from langchain_openai import ChatOpenAI  # only needed for real runs

        self.name = name
        self.chat = ChatOpenAI(model=name, temperature=0, timeout=30, max_retries=2,
                               max_tokens=1500, **options)

    def generate(self, task, output, context):
        # Function calling rather than strict JSON schema: our models have optional fields.
        # Whatever comes back is validated by the caller and checked again by rules.py.
        structured = self.chat.with_structured_output(output, method="function_calling")
        return structured.invoke([("system", system_prompt(task)),
                                  ("human", json.dumps(context))])


class FakeModel:
    """No AI. Fixed answers so the graph can be run and tested without a key."""

    name = "fake-model"

    def generate(self, task, output, context):
        if task == "checker":
            return output(conflict="yes", reason="FAKE MODEL: passages were not compared.")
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
