#!/usr/bin/env bash
# Run the real backend (port 8000) and the frontend (port 3000) wired together, no mock.
# Usage: ./dev.sh        then open http://localhost:3000   (Ctrl+C stops both)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

[ -x "$ROOT/api/.venv/bin/uvicorn" ] || { echo "api venv missing: cd api && python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt"; exit 1; }
[ -d "$ROOT/web/node_modules" ] || (cd "$ROOT/web" && npm ci)

(cd "$ROOT/api" && exec .venv/bin/uvicorn app.main:app --port 8000) &
API_PID=$!
trap 'kill $API_PID 2>/dev/null || true' EXIT INT TERM

for _ in $(seq 1 30); do curl -sf localhost:8000/api/health >/dev/null && break; sleep 1; done
curl -sf localhost:8000/api/health >/dev/null || { echo "API did not start"; exit 1; }
echo "API ready on http://localhost:8000"

# Real env vars win over web/.env.local, so this always talks to the real API.
cd "$ROOT/web" && NEXT_PUBLIC_API_URL=http://localhost:8000 NEXT_PUBLIC_USE_MOCK=0 npm run dev
