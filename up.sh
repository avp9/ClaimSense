#!/usr/bin/env bash
# Run the whole stack in containers.
# Usage: ./up.sh [--port PORT]   start (builds the image if the code changed)
#        ./up.sh --down          stop; data is kept
#        ./up.sh --reset         stop and delete the container data
#        ./up.sh --token USER ROLE   print a development token from the running stack
#        ./up.sh --passwords         print the demo sign-ins of the running stack
set -euo pipefail
cd "$(dirname "$0")"

export GATEWAY_PORT="${GATEWAY_PORT:-8000}"
DOWN=0
RESET=0
TOKEN_USER=""
TOKEN_ROLE=""
PASSWORDS=0
usage() { echo "Usage: ./up.sh [--port PORT] | --down | --reset | --token USER ROLE | --passwords"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) GATEWAY_PORT="${2:?--port needs a value}"; shift 2 ;;
    --down) DOWN=1; shift ;;
    --passwords) PASSWORDS=1; shift ;;
    --reset) RESET=1; shift ;;
    --token) TOKEN_USER="${2:?--token needs a user and a role}"; TOKEN_ROLE="${3:?--token needs a user and a role}"; shift 3 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if ! [[ "$GATEWAY_PORT" =~ ^[0-9]+$ ]] || (( 10#$GATEWAY_PORT < 1 || 10#$GATEWAY_PORT > 65535 )); then
  echo "Invalid port: $GATEWAY_PORT" >&2
  exit 2
fi

source scripts/compose_env.sh

if [[ -n "$TOKEN_USER" ]]; then
  exec docker compose exec -T gateway python -m claims_management.tokens --user "$TOKEN_USER" --role "$TOKEN_ROLE"
fi
if (( PASSWORDS )); then
  exec docker compose exec -T gateway cat /data/demo_passwords
fi
if (( RESET )); then
  exec docker compose down --volumes
fi
if (( DOWN )); then
  exec docker compose down
fi

docker compose build claims
docker compose up --detach --wait
echo "Gateway ready at http://127.0.0.1:$GATEWAY_PORT/docs   (stop with ./up.sh --down)"
