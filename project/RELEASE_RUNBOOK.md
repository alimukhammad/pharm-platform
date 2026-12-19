# Local/staging deployment and recovery

## Deployment

Docker with Compose v2, Python 3, and authorized host access are prerequisites.
Keep this prototype on loopback with no public ingress to its API, UI or database.

```sh
python3 scripts/init-env.py
docker compose config --quiet
docker compose up --build -d --wait
python3 scripts/check-health.py
docker compose ps
```

The env generator refuses overwrites and creates owner-only random tokens and
DB credentials. The API startup validates config, runs migrations and only
then serves requests. The API runs as non-root with read-only root FS, bounded
temporary storage, dropped capabilities and no-new-privileges. The database
is not published. Compose is configured for local/staging use, not public
production. The four role tokens are shared development credentials; real SSO
and individual identity are outstanding.

For demonstration on an authorized remote VM with SSH, start Compose there
and use a local tunnel (substitute the approved host/user):
```sh
ssh -N -L 5173:127.0.0.1:5173 -L 8000:127.0.0.1:8000 user@approved-host
```
Open http://localhost:5173 locally. Restrict host ingress to approved SSH
access. No publicly hosted service has been deployed by this repository.
Do not expose the UI using a public reverse proxy before production auth/TLS
and security review.

## Upgrading from 0.10

Record release, git ref, Compose volume/project and current data counts.
Back up, verify and restore to an isolated database before upgrading.
Preserve the existing env, database password, DB volume and source artifacts.
Historical migrations 004–009 are unchanged; 010 adds indexes. Run
`docker compose up --build -d --wait`, check readiness and inspect reports.
No `docker compose down -v` on a real database. If an upgrade fails, stop,
investigate and restore a verified pre-upgrade backup to a separate DB before
switching the application after approval. Old release code intentionally
rejects unknown newer migration ledgers.

## Monitoring

`python3 scripts/check-health.py` returns non-zero if liveness/readiness are
not successful through the frontend proxy. Configure an approved host scheduler
or external monitoring system to alert on nonzero results; do not include tokens
or source contents in logs. Admin → Operational status shows status groups and
latency buckets since process start, schema state, latest receipt, batch and
failure counts, and unverified freshness. Counters are per process, volatile,
not durable SLO telemetry; no remote alert service configured.

Source upload recency is not publication freshness. Cadences must be approved
before defining stale thresholds. Failed or rejected sources require operator
review before any new ingestion; no automatic promotion is enabled.

## Backup / recovery

```sh
mkdir -p backups && chmod 700 backups
bash scripts/backup-postgres.sh backups/pharma-milestone.dump
bash scripts/restore-drill.sh backups/pharma-milestone.dump
docker compose exec api python -m app.release verify
```

Backup and manifest contain sensitive data; keep private, encrypted and use
approved retention. The drill checks SHA, restores a unique disposable DB,
verifies migrations and archived artifact/report checksums, then drops the
scratch DB. Do not point the drill at the working DB. A backup is not considered
recoverable until a restore is verified. Legacy external archives require
separate backups. Docker-based backup/restore and hosted production still need
execution evidence. SQLite local recovery tests do not establish PostgreSQL
production recovery.

## Security and incident handling

Rotate role tokens on suspected exposure; stop/restart API after authorized
rotation. DB password must be changed in PostgreSQL and the env consistently.
Do not log authorization headers, bodies, raw source bytes or reviewer notes.
Do not bypass TLS verification. In a suspected exposure, restrict access,
preserve evidence under authorized incident procedures, rotate credentials
and investigate before resuming. Actual individual authentication, runtime DB
least privilege, TLS, scanning, monitoring persistence, restore testing and
production incident procedures are still required.
