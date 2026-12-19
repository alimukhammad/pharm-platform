# Sprint 12 — v0.12.0, hackathon visual experience

## Delivered
- Visual executive overview: four animated metrics, eight data charts and an
  interactive geography map. Donut legends, unit/measure switches, chart data
  tables, responsive grid and region selection/zoom/reset.
- GSAP 3.15.1 / @gsap/react 2.1.2 scoped animation context, count-up, chart
  geometry reveals, map zoom, dashboard and navigation entrance; immediate
  display and reduced-motion support. Charts use Recharts 3.11.3.
- PharmaGuard outcome and reviewer-state charts; PharmaWatch supply scenario
  and trade charts plus neutral reference map.
- GeoBoundaries 14 ADM1 polygon features; mapped boundaries represented 2017,
  sourced from OpenStreetMap/Wambacher via geoBoundaries. GeoJSON bundled
  unchanged, with license and attribution. No government endorsement implied.
- No-login public preview offers only invented, in-memory values. Protected
  workspace reads existing API and replaces, never combines, the preview.
  No invented preview values are persisted/exported. No regional observations
  available. The neutral actual-workspace map is geography only.
- Executive API now returns bounded exact-classification/flow World-only annual
  series with row provenance (up to 24 series, 12 observed years per series,
  explicit truncation flag), no partner double count or missing-year fill.
- New and existing localization keys for English, Uzbek and Russian (partial).
- Vite production build and standalone HTML generator (bundled map, fonts,
  charts and script; file protocol disables protected operations).
- Source workbook and actual API response remain private; no source files or
  credentials included in release. The existing test-only fixture stays segregated.

## Verification
- 68/68 SQLite regression tests, with authorized private reference workbook
  available locally; 68/68 PostgreSQL regression tests (temporary local database).
- Nine Chromium workflow suites passed on final full run (dashboard, import,
  reconciliation, Guard, Watch, executive, analyst, locale, catalogue).
  One earlier Guard browser run timed out on a click; repeat completed.
- Standalone file inspection and test: no HTTP requests or page errors, 14
  regions, trade toggle, selection and protected action notice.
- Dashboard screenshot inspection at 1440x1080 and mobile 390x844;
  reduced motion, no horizontal overflow at tested mobile viewport.
- TypeScript and Vite production build succeeded. Vite reports single JS chunk
  approximately 1.03 MB (315 KB gzip); future production optimization needed.

## Remaining
- No live government regional data, operational inventory or confirmed price
  violations. Source rights/access and accuracy remain independent gates.
- Existing staging/role-token architecture is not production SSO; no live
  deployment or Docker/Compose validation for this sprint.
- Complete localization, independent accessibility audit, cross-browser
  performance, and bundle splitting for the full site. Standalone demo remains a
  single file; it previews the overview, not the full application.
- Local release only; remote repository push is not confirmed.
