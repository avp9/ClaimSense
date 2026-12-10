# Sourced from the ClaimSense folder: create secrets if needed and export them for Compose.
source scripts/dev_secrets.sh
export CLAIMS_JWT_SECRET="${CLAIMS_JWT_SECRET:-$(cat .jwt_secret)}"
export GATEWAY_SERVICE_KEY="${GATEWAY_SERVICE_KEY:-$(cat .service_key_gateway)}"
export DOCUMENTS_SERVICE_KEY="${DOCUMENTS_SERVICE_KEY:-$(cat .service_key_documents)}"
export POLICY_SERVICE_KEY="${POLICY_SERVICE_KEY:-$(cat .service_key_policy)}"
