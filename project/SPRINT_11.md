# Sprint 11 — staging readiness and public source release

Version 0.11.0 (18 December 2026).

- Clean public repository baseline: no private original workbook, API response,
  operating DB, credentials, raw archives, build caches or historical QA logs.
  A wholly invented trade fixture is reserved for disposable test mode.
- Added checksum-checked, source-allowlisted offline intake contract; no
  network access or automated promotion. Admin can review batch/failure counts,
  last receipt and unknown freshness.
- Added nine portable indexes and removed ingestion history's N+1 lookup.
  No production capacity or latency benchmark asserted.
- Added English, Uzbek and Russian language preference and translated primary
  page titles, navigation, workflow controls and key warnings. Detailed
  dynamic evidence, messages, some labels and report outputs remain English.
  Native speaker and accessibility review are needed.
- Added protected operations endpoint and admin panel; request counts and
  coarse latency buckets are process-local and reset on restart.
- Hardened local Compose API container and validation error messages.
  Staging is loopback-only; actual hosting, TLS and SSO are not supplied.
- Added regression tests for source fixture rejection, role gates, connector
  integrity/idempotency and database indexes; localization and operations UI
  have browser coverage. CI includes an executable Compose validation job.
- Added government demo guide, seed script, deployment/recovery instructions
  and health probe. Do not use a QA fixture as source data.

## Local verification

67 backend regression cases passed on SQLite and real PostgreSQL with the
authorized original workbook held outside the public repository. Eight
Chromium workflows passed (ingestion, reconciliation, guard, watch, executive,
analyst, language/operations and catalogue); TypeScript/Vite build passed.
Docker is unavailable in the development environment; CI Compose execution,
hosted CI, recovery under Docker and remote hosting remain unverified.
