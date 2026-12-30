"""Run the pipeline for one claim against a running gateway.

    python3 -m agents.run CLM-2024-2822                # real model, traced, not saved
    python3 -m agents.run CLM-2024-2822 --save         # also store the draft
    python3 -m agents.run CLM-2024-2822 --model fake   # free: no model, no tracing
    python3 -m agents.run --all --save --model fake    # every claim assigned to the pipeline

Keys are read from .env (OPENAI_API_KEY, LANGSMITH_API_KEY). Synthetic data only.
"""
import argparse
import os
import sys
import time
import uuid

import httpx
from langchain_core.callbacks import get_usage_metadata_callback

from common.auth import issue_token
from common.config import load_secret

from .env import load_env
from .gateway_client import GatewayClient, GatewayError
from .graph import build_graph
from .model import FakeModel, real_model
from .state import GraphState
from .tracing import make_tracer


def review(claim_id: str, args, model, gateway: GatewayClient, tracer) -> GraphState | None:
    """One claim through the graph, then tell the gateway how it went."""
    config, run_id = {}, uuid.uuid4()
    if tracer:
        config = {"callbacks": [tracer], "run_id": run_id, "run_name": "claim-review",
                  "metadata": {"claim_id": claim_id, "model": model.name}}
    graph = build_graph(model, gateway)
    started = time.perf_counter()
    try:
        with get_usage_metadata_callback() as usage:
            state = GraphState.model_validate(graph.invoke(
                GraphState(claim_id=claim_id, save=args.save,
                           trace_id=str(run_id) if tracer else None), config))
    except GatewayError as error:
        print(f"{claim_id} stopped: {error}", file=sys.stderr)
        return None
    used = usage.usage_metadata.values()
    try:
        gateway.report_review({
            "run_id": str(run_id), "claim_id": claim_id, "model": model.name,
            "duration_ms": round((time.perf_counter() - started) * 1000),
            "input_tokens": sum(u["input_tokens"] for u in used),
            "output_tokens": sum(u["output_tokens"] for u in used),
            "redrafts": max(state.draft_attempts - 1, 0), "fallback": "fallback" in state.path})
    except (GatewayError, httpx.HTTPError, ValueError) as error:
        print(f"{claim_id}: figures not recorded ({error})", file=sys.stderr)
    return state


def show(state: GraphState, args, model) -> None:
    print("Model:", model.name)
    print("Path:", " -> ".join(state.path))
    for error in state.errors:
        print("Rejected:", error)
    if state.model_failed:
        print("Model unavailable:", state.model_failed)
    print(state.recommendation.model_dump_json(indent=2))
    print(f"Saved as version {state.saved['version']}." if state.saved and "version" in state.saved
          else "Saved." if state.saved else "Not saved (use --save).")
    print(f"Trace: {state.trace_id} (LangSmith project "
          f"{os.environ.get('LANGSMITH_PROJECT', 'claimsense')})" if state.trace_id else "Not traced.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("claim_id", nargs="?")
    parser.add_argument("--all", action="store_true", help="review every claim the user can see")
    parser.add_argument("--gateway", default="http://127.0.0.1:8000")
    parser.add_argument("--user", default="agent-1", help="agent_service user with access to the claim")
    parser.add_argument("--save", action="store_true", help="store the draft recommendation")
    parser.add_argument("--model", choices=["openai", "fake"], default="openai")
    parser.add_argument("--no-trace", action="store_true", help="do not send traces to LangSmith")
    args = parser.parse_args()
    if bool(args.claim_id) == args.all:
        parser.error("give a claim ID or --all")

    load_env()
    model, tracer, flush = FakeModel(), None, None
    if args.model == "openai":
        try:
            model = real_model()
        except ValueError as error:
            print(error, file=sys.stderr)
            return 1
        if not args.no_trace and os.environ.get("LANGSMITH_API_KEY"):
            tracer, flush = make_tracer()

    token = issue_token(load_secret(), args.user, "agent_service", minutes=60 if args.all else 10)
    with httpx.Client(base_url=args.gateway, timeout=30, trust_env=False) as http:
        gateway = GatewayClient(http, token)
        try:
            if not args.all:
                state = review(args.claim_id, args, model, gateway, tracer)
                if state:
                    show(state, args, model)
                return 0 if state else 1
            failed = 0
            for claim_id in gateway.assigned_claims():
                state = review(claim_id, args, model, gateway, tracer)
                failed += state is None
                if state:
                    print(f"{claim_id}: {state.recommendation.outcome.value}"
                          f" ({state.recommendation.produced_by})")
            return 1 if failed else 0
        except GatewayError as error:
            print(f"Stopped: {error}", file=sys.stderr)
            return 1
        except httpx.HTTPError:
            print(f"Cannot reach the gateway at {args.gateway}. Start it with ./start_all.sh or ./up.sh.",
                  file=sys.stderr)
            return 1
        finally:
            if flush:
                flush()


if __name__ == "__main__":
    sys.exit(main())
