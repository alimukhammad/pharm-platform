# Requirements trace and release acceptance (v0.10.0)

Reviewed the provided PRD and technical requirements planning documents.
This table distinguishes local prototype evidence from unmet production/data
requirements. The development sequence being complete does not mean every
product requirement is ready for operational use.

| Requirement | Prototype evidence | Remaining gate |
|---|---|---|
| FR-01 canonical medicines and identifiers | Indexed research catalogue, deterministic reconciliation, exact ID history | Canonical identity approval and official State Register missing |
| FR-02 source provenance | URL, date where provided, receipt timestamp, original bytes and checksum; source evidence register | Rights and cadence verification, formal source owner approval |
| FR-03 Excel/CSV/API/web ingestion | Authorized MPA/State CSV/XLSX/ZIP, supplied Comtrade JSON manual ingestion | Live verified connectors; production statistics ingestion |
| FR-04 validation/rejected rows | Staging status, issues, failed archive retention, review transitions | Scale and file isolation validation |
| FR-05 freshness and ingestion health | Source statuses, dates and persisted dashboard | Confirm source update cadence; automatic staleness policy |
| FR-06 applicable official price/effective period | Preserve source currency, VAT/basis and effective fields where supplied | Actual workbook lacks dates; no verified operational comparison |
| FR-07 exact/reviewed matching | Synthetic exact fixture gate and research reconciliation | Live operational observations and confirmed canonical product scope |
| FR-08 synthetic labels/no violations | Persistent invented-only inputs, explicit labels and rule gates | Stakeholder acceptance |
| FR-09 public aggregate trade/production | Exact reviewed supplied 2025 Comtrade record; scope and year compare | No supplied historical/partner/production data, no invented national series |
| FR-10 scenario simulation | Synthetic constant-demand/lead-time calculations, stored inputs and rule | Real stock/demand prohibited pending authorized project scope |
| FR-11 evidence and human review | Persistent synthetic review events, research links and role/time audit | Individual identity, signed audit, real source approval |
| FR-12 reports | Six immutable snapshots, CSV/JSON, evidence classes and checksums | Redistribution rights, capacity and stakeholder acceptance |
| FR-13 English UI/localization | English interface | Full Uzbek/Russian translation and localization engineering |
| Security | Four local role groups, guarded routes, bounded uploads, strong generated secrets, role-specific raw data/notes | Individual authentication, HTTPS, least-privilege DB runtime role, privacy and security assessment |
| Performance | Real workbook parsed/indexed in QA | 3-second common-view target not load-tested; capacity not asserted |
| Accessibility | React labels, responsive layout, browser workflows | WCAG 2.1 AA audit not performed |
| Operations | Tracked migration ledger and readiness, backup scripts, tested SQLite recovery, CI config | Actual Compose and PostgreSQL restore drill, hosted CI, monitoring and deployment |
| Data gate | User-provided input retained with unverified labels | Need official State Register, source authority, license/reuse and cadence verification |

## 0.11 engineering increment

A checksum-checked offline connector contract, protected operational counters,
additional list indexes, loopback-only staging runbook, and initial Uzbek/Russian
UI translations are implemented. Native language review, full localization,
source enablement, hosted monitoring, real authentication and deployment are
still open; none of the source/production acceptance gates above are waived.
