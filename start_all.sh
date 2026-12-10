#!/usr/bin/env bash
# Start the three services and the gateway together. Ctrl+C stops all four.
# Usage: ./start_all.sh [--port N] [--claims-port N] [--documents-port N] [--policy-port N]
set -euo pipefail
cd "$(dirname "$0")"

PORT=8000 CLAIMS_PORT=8001 DOCUMENTS_PORT=8002 POLICY_PORT=8003
usage() { echo "Usage: ./start_all.sh [--port N] [--claims-port N] [--documents-port N] [--policy-port N]"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) PORT="${2:?--port needs a value}"; shift 2 ;;
    --claims-port) CLAIMS_PORT="${2:?}"; shift 2 ;;
    --documents-port) DOCUMENTS_PORT="${2:?}"; shift 2 ;;
    --policy-port) POLICY_PORT="${2:?}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

for p in "$PORT" "$CLAIMS_PORT" "$DOCUMENTS_PORT" "$POLICY_PORT"; do
  if ! [[ "$p" =~ ^[0-9]+$ ]] || (( 10#$p < 1 || 10#$p > 65535 )); then
    echo "Invalid port: $p" >&2; exit 2
  fi
  # A port already in use would otherwise leave an old server answering in place of a new one.
  if lsof -nP -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $p is already in use. Stop that process or choose another port." >&2; exit 1
  fi
done

source scripts/dev_secrets.sh
export CLAIMS_URL="http://127.0.0.1:$CLAIMS_PORT"
export DOCUMENTS_URL="http://127.0.0.1:$DOCUMENTS_PORT"
export POLICY_URL="http://127.0.0.1:$POLICY_PORT"

PIDS=()
trap 'kill "${PIDS[@]}" 2>/dev/null || true; wait 2>/dev/null || true' EXIT
trap 'exit 130' INT TERM

./start.sh --port "$CLAIMS_PORT" & PIDS+=($!)
./start_documents.sh --port "$DOCUMENTS_PORT" & PIDS+=($!)
./start_policy.sh --port "$POLICY_PORT" & PIDS+=($!)
./start_gateway.sh --port "$PORT" & PIDS+=($!)

# If any one stops, stop the rest.
while true; do
  for pid in "${PIDS[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then echo "A service stopped; shutting down." >&2; exit 1; fi
  done
  sleep 1
done
