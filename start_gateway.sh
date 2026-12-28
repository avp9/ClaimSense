#!/usr/bin/env bash
# Start the gateway. The three services must be running (or use ./start_all.sh).
# Usage: ./start_gateway.sh [--port PORT] [--host HOST]
set -euo pipefail
cd "$(dirname "$0")"

PORT=8000
HOST=127.0.0.1

usage() { echo "Usage: ./start_gateway.sh [--port PORT] [--host HOST]"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) PORT="${2:?--port needs a value}"; shift 2 ;;
    --host) HOST="${2:?--host needs a value}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if ! [[ "$PORT" =~ ^[0-9]+$ ]] || (( 10#$PORT < 1 || 10#$PORT > 65535 )); then
  echo "Invalid port: $PORT" >&2
  exit 2
fi

source scripts/dev_secrets.sh

python3 -m gateway.seed

exec python3 -m uvicorn --factory gateway.main:create_app --host "$HOST" --port "$PORT"
