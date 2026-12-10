#!/usr/bin/env bash
# Check a running stack. Usage: scripts/smoke_test.sh [gateway port]
set -euo pipefail
cd "$(dirname "$0")/.."
export GATEWAY_PORT="${1:-8000}"
source scripts/compose_env.sh
URL="http://127.0.0.1:$GATEWAY_PORT"
fail() { echo "FAIL: $1" >&2; exit 1; }

token=$(docker compose exec -T gateway python -m claims_management.tokens --user adj-1 --role adjuster)

status=$(curl -s -o /dev/null -w "%{http_code}" "$URL/claims/CLM-2024-2822/dossier")
[[ "$status" == 401 ]] || fail "request without a token returned $status"

curl -sf -H "Authorization: Bearer $token" "$URL/claims/CLM-2024-2822/dossier" |
  python3 -c '
import json, sys
dossier = json.load(sys.stdin)
facts = dossier["computed_facts"]
assert facts["not_in_force_reason"] == "after_term", facts
assert facts["missing_documents"] == ["police_report", "photo"], facts
assert len(dossier["documents"]) == 2
' || fail "dossier is wrong"

for service in claims documents policy; do
  published=$(docker inspect -f '{{len .HostConfig.PortBindings}}' "$(docker compose ps -q $service)")
  [[ "$published" == 0 ]] || fail "$service publishes a port"
done

user=$(docker compose exec -T gateway id -u)
[[ "$user" != 0 ]] || fail "containers run as root"

echo "Smoke test passed"
