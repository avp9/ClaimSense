"""Run the pipeline for one claim against a running gateway.

    python3 -m agents.run CLM-2024-2822                # real model, traced, not saved
    python3 -m agents.run CLM-2024-2822 --save         # also store the draft
    python3 -m agents.run CLM-2024-2822 --model fake   # free: no model, no tracing

Keys are read from .env (OPENAI_API_KEY, LANGSMITH_API_KEY). Synthetic data only.
"""
import argparse
import os
import sys
import uuid

import httpx

from common.auth import issue_token
from common.config import load_secret

from .env import load_env
from .gateway_client import GatewayClient, GatewayError
from .graph import build_graph
from .model import FakeModel, OpenAIModel
from .state import GraphState
from .tracing import make_tracer


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("claim_id")
    parser.add_argument("--gateway", default="http://127.0.0.1:8000")
    parser.add_argument("--user", default="agent-1", help="agent_service user with access to the claim")
    parser.add_argument("--save", action="store_true", help="store the draft recommendation")
    parser.add_argument("--model", choices=["openai", "fake"], default="openai")
    parser.add_argument("--no-trace", action="store_true", help="do not send traces to LangSmith")
    args = parser.parse_args()

    load_env()
    model, config, flush = FakeModel(), {}, None
    if args.model == "openai":
        if not os.environ.get("OPENAI_API_KEY"):
            print("OPENAI_API_KEY is not set. Add it to .env, or use --model fake.", file=sys.stderr)
            return 1
        model = OpenAIModel(os.environ.get("CLAIMSENSE_MODEL", "gpt-4o-mini"))
        if not args.no_trace and os.environ.get("LANGSMITH_API_KEY"):
            tracer, flush = make_tracer()
            run_id = uuid.uuid4()
            config = {"callbacks": [tracer], "run_id": run_id, "run_name": "claim-review",
                      "metadata": {"claim_id": args.claim_id, "model": model.name}}

    token = issue_token(load_secret(), args.user, "agent_service", minutes=10)
    with httpx.Client(base_url=args.gateway, timeout=30, trust_env=False) as http:
        graph = build_graph(model, GatewayClient(http, token))
        try:
            state = GraphState.model_validate(
                graph.invoke(
                    GraphState(claim_id=args.claim_id, save=args.save,
                               trace_id=str(config["run_id"]) if config else None), config))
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
