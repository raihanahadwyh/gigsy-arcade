#!/usr/bin/env bash
# Start the gateway, the three games and the Nuxt dev server. Ctrl+C stops everything.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD"
pids=()
start() { (cd "$1" && SERVICE_NAME=$1 .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port "$2" --no-proxy-headers --no-server-header) & pids+=($!); }
start gateway 8300
start mystery 8301
start kitchen 8302
start quiz 8303
(cd web && NUXT_GATEWAY_URL=http://127.0.0.1:8300 npm run dev) & pids+=($!)
trap 'kill ${pids[*]} 2>/dev/null' INT TERM EXIT
echo "Gigsy is starting on http://localhost:3100 (Mailpit: http://localhost:8025)"
wait
