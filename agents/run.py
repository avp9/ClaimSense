"""Run the pipeline for one claim against a running gateway.

    python3 -m agents.run CLM-2024-2822            # print only
    python3 -m agents.run CLM-2024-2822 --save     # also store the draft

Only the fake model exists so far, so nothing is saved unless you ask.
"""
import argparse
import sys

import httpx

from common.auth import issue_token
from common.config import load_secret

from .gateway_client import GatewayClient, GatewayError
from .graph import build_graph
from .model import FakeModel
from .state import GraphState


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("claim_id")
    parser.add_argument("--gateway", default="http://127.0.0.1:8000")
    parser.add_argument("--user", default="agent-1", help="agent_service user with access to the claim")
    parser.add_argument("--save", action="store_true", help="store the draft recommendation")
    args = parser.parse_args()

    token = issue_token(load_secret(), args.user, "agent_service", minutes=10)
    with httpx.Client(base_url=args.gateway, timeout=30, trust_env=False) as http:
        graph = build_graph(FakeModel(), GatewayClient(http, token))
        try:
            state = GraphState.model_validate(
                graph.invoke(GraphState(claim_id=args.claim_id, save=args.save)))
        except GatewayError as error:
            print(f"Stopped: {error}", file=sys.stderr)
            return 1
        except httpx.HTTPError:
            print(f"Cannot reach the gateway at {args.gateway}. Start it with ./start_all.sh or ./up.sh.",
                  file=sys.stderr)
            return 1
    print("Path:", " -> ".join(state.path))
    for error in state.errors:
        print("Rejected:", error)
    print(state.recommendation.model_dump_json(indent=2))
    print(f"Saved as version {state.saved['version']}." if state.saved and "version" in state.saved
          else "Saved." if state.saved else "Not saved (use --save).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
