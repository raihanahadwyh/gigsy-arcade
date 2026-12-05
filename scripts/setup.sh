#!/usr/bin/env bash
# Developer setup (Linux/macOS): one virtual environment per service, Nuxt packages, and Docker services.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
"$PY" -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ needed"'
for svc in gateway mystery kitchen quiz; do
  echo "==> $svc"
  [ -d "$svc/.venv" ] || "$PY" -m venv "$svc/.venv"
  "$svc/.venv/bin/pip" install -q --upgrade pip
  "$svc/.venv/bin/pip" install -q -r "$svc/requirements.txt"
done
echo "==> web"
(cd web && npm ci --no-audit --no-fund)
[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example. Fill in the values (see DEVELOPING.md)."; }
if command -v docker >/dev/null; then docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis mailpit; fi
echo "Setup done. Next: scripts/start.sh"
