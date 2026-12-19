#!/usr/bin/env bash
set -euo pipefail
umask 077
# Run from project root while the local Compose DB is healthy.
dest="${1:?Usage: scripts/backup-postgres.sh PATH.dump}"
[[ ! -e "$dest" && ! -e "$dest.sha256" ]] || { echo "Destination exists; refusing to overwrite." >&2; exit 1; }
temp=$(mktemp "${dest}.partial.XXXXXX")
trap 'rm -f -- "$temp"' EXIT
docker compose exec -T db sh -ec 'pg_dump -Fc --no-owner --no-privileges -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$temp"
docker compose exec -T db pg_restore --list < "$temp" > /dev/null
ln -- "$temp" "$dest"
(cd "$(dirname "$dest")" && sha256sum "$(basename "$dest")" > "$(basename "$dest").sha256")
printf 'Backup written; validate by restoring into a disposable database. Keep both files private.\n'
