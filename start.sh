#!/usr/bin/env bash
# Start the ClaimsManagement service.
# Usage: ./start.sh [--port PORT] [--host HOST] [--no-seed]
set -euo pipefail
cd "$(dirname "$0")"

PORT=8001
HOST=127.0.0.1
SEED=1

usage() { echo "Usage: ./start.sh [--port PORT] [--host HOST] [--no-seed]"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) PORT="${2:?--port needs a value}"; shift 2 ;;
    --host) HOST="${2:?--host needs a value}"; shift 2 ;;
    --no-seed) SEED=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if ! [[ "$PORT" =~ ^[0-9]+$ ]] || (( 10#$PORT < 1 || 10#$PORT > 65535 )); then
  echo "Invalid port: $PORT" >&2
  exit 2
fi

source scripts/dev_secrets.sh

if (( SEED )); then
  python3 -m claims_management.seed
fi

exec python3 -m uvicorn --factory claims_management.main:create_app --host "$HOST" --port "$PORT"
