#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${PYTHON:=python3}"
: "${BROWSER_PYTHON:=$PYTHON}"
export APP_MODE=test
export VITE_API_BASE_URL=http://127.0.0.1:8000
export INGEST_ADMIN_TOKEN=ci-admin-disposable-only INGEST_REVIEWER_TOKEN=ci-reviewer-disposable-only
export INGEST_VIEWER_TOKEN=ci-viewer-disposable-only INGEST_ANALYST_TOKEN=ci-analyst-disposable-only
export SMOKE_ADMIN_TOKEN="$INGEST_ADMIN_TOKEN" SMOKE_REVIEWER_TOKEN="$INGEST_REVIEWER_TOKEN"
temp=$(mktemp -d)
(cd frontend; exec npm run dev -- --host 127.0.0.1 --port 5173 --strictPort) > "$temp/vite.log" 2>&1 &
ui=$!
cleanup(){ kill "$ui" "${api:-}" 2>/dev/null || true; rm -rf "$temp"; }
trap cleanup EXIT
wait_url(){ for n in $(seq 1 60); do if curl -fsS "$1" >/dev/null 2>&1; then return; fi; sleep 1; done; return 1; }
wait_url http://127.0.0.1:5173/
suites=(dashboard toast full_demo import_center reconciliation guard watch column_filters executive analyst locale)
if [[ -n "${TEST_REFERENCE_WORKBOOK:-}" ]]; then suites+=(catalogue); fi
for suite in "${suites[@]}"; do
 export DATABASE_URL="sqlite:///$temp/$suite.db"
 (cd backend; PYTHONPATH=. "$PYTHON" -m app.release migrate) >/dev/null
 (cd backend; PYTHONPATH=. exec "$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log) > "$temp/api.log" 2>&1 &
 api=$!
 wait_url http://127.0.0.1:8000/ready
 "$BROWSER_PYTHON" "frontend/tests/smoke_$suite.py"
 kill "$api"; wait "$api" || true; unset api
done
