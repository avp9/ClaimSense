# Sourced by the start scripts: create local development secrets on first run.
make_secret() {  # $1 = file, $2 = environment variable that overrides it
  if [[ -z "${!2:-}" && ! -f "$1" ]]; then
    (umask 077; python3 -c "import secrets; print(secrets.token_hex(32))" > "$1")
    echo "Created a development secret in $1"
  fi
}
make_secret .jwt_secret CLAIMS_JWT_SECRET
make_secret .service_key_gateway GATEWAY_SERVICE_KEY
make_secret .service_key_documents DOCUMENTS_SERVICE_KEY
make_secret .service_key_policy POLICY_SERVICE_KEY
