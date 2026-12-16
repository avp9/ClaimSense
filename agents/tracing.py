"""LangSmith tracing with identity and history fields masked before anything is sent."""
import os
import re

from pydantic import BaseModel

# Kept out of traces: the models never see these, so LangSmith does not need them either.
PRIVATE = {"ClaimantToken", "ClaimHistory", "AdjusterDecisions", "AgentRecommendedDecision",
           "listed_driver_tokens"}
CLAIMANT = re.compile(r"CLMNT-[A-Za-z0-9-]+")


def mask(value):
    if isinstance(value, BaseModel):
        value = value.model_dump()
    if isinstance(value, dict):
        return {k: "[masked]" if k in PRIVATE else mask(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask(v) for v in value]
    if isinstance(value, str):
        return CLAIMANT.sub("[masked]", value)
    return value


def make_tracer(**client_options):
    """A LangChain callback that sends masked runs. Returns (callback, flush)."""
    from langchain_core.tracers.langchain import LangChainTracer
    from langsmith import Client

    # Environment-driven tracing would add a second, unmasked tracer.
    os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"
    client = Client(hide_inputs=mask, hide_outputs=mask, **client_options)
    project = os.environ.get("LANGSMITH_PROJECT", "claimsense")
    tracer = LangChainTracer(project_name=project, client=client)

    def flush():
        tracer.wait_for_futures()
        client.flush()

    return tracer, flush
