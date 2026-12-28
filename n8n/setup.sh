#!/bin/sh
# Create the backend API key credential in n8n and import both workflows.
# Run once from the project root, with the services up. Running it again resets the workflows,
# so the Google accounts would have to be selected in them again.
set -eu
dc() { docker compose -f infra/docker-compose.yml "$@"; }
api_key=$(grep '^API_KEY=' .env | cut -d= -f2-)

printf '[{"id":"gstBackendKey001","name":"Invoice backend API key","type":"httpHeaderAuth","data":{"name":"X-API-Key","value":"%s"}}]' "$api_key" |
  dc exec -T n8n sh -c 'umask 077; cat > /tmp/cred.json && n8n import:credentials --input=/tmp/cred.json; status=$?; rm -f /tmp/cred.json; exit $status'
dc exec -T n8n n8n import:workflow --input=/workflows/workflow-a-intake.json
dc exec -T n8n n8n import:workflow --input=/workflows/workflow-b-export.json
