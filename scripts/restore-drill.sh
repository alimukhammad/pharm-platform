#!/usr/bin/env bash
set -euo pipefail
umask 077
backup="${1:?Usage: scripts/restore-drill.sh PATH.dump}"
(cd "$(dirname "$backup")" && sha256sum --check "$(basename "$backup").sha256")
# Never target the live database. Unique dedicated scratch database, always removed.
scratch="pharma_restore_drill_$(date +%s)_${RANDOM}_$$"
docker compose exec -T db sh -ec 'createdb -U "$POSTGRES_USER" "$1"' sh "$scratch"
cleanup() { docker compose exec -T db sh -ec 'dropdb -U "$POSTGRES_USER" "$1"' sh "$scratch"; }
trap cleanup EXIT
docker compose exec -T db sh -ec 'pg_restore --exit-on-error --no-owner --no-privileges -U "$POSTGRES_USER" -d "$1"' sh "$scratch" < "$backup"
# PostgreSQL URL is composed inside api process; no credentials printed.
docker compose exec -T api python -c '
import os,sys,json
from urllib.parse import urlsplit,urlunsplit
from app.release import verify
from app.staging_store import Store
u=urlsplit(os.environ["DATABASE_URL"]); u=urlunsplit(u._replace(path="/"+sys.argv[1]))
r=verify(Store(u)); print(json.dumps(r)); sys.exit(bool(r["errors"]))
' "$scratch"
echo "Disposable restore verified; scratch database will be removed."
