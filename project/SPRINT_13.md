# Sprint 13 — v0.13.0, violet and decision-led dashboard

## Delivered
- Violet visual identity for navigation, hero, chart accents and controls, with amber/red reserved for actual workflow warnings and synthetic risk categories.
- Decision priorities at the top of the executive homepage: price monitoring (ambiguous/unmatched source rows), supply resilience (annual World trade records), and evidence quality (rows lacking source effective dates).
- Each selectable question describes the limitation, recommended next step, and an evidence action. Preview mode jumps to the related chart. Protected mode navigates to the appropriate existing workspace based on saved evidence availability. No workflow writes are triggered from the decision cards.
- Removed the arbitrary illustrative regional score from the map, including the heat scale. All regions show unavailable evidence; violet indicates selection, not actual risk or performance. Retained real geographic shapes, keyboard selection, dropdown, zoom and reset.
- Added English, Uzbek and Russian decision-panel strings, with translation review still required.
- Kept prior GSAP animation behavior and reduced-motion support.

## Verification
- TypeScript/Vite production build succeeded; single JS chunk approximately 1.04 MB, still needs production bundle optimization.
- 68/68 SQLite backend regression tests with authorized private workbook; previous Sprint 12 had 68/68 PostgreSQL, not rerun this sprint.
- Nine Chromium local-app workflows completed. Dashboard tests cover decision selection, chart focus, protected empty evidence, map selection, zoom, unit changes, invalid-token clearing and mobile viewport.
- Offline file opened in Chromium with no HTTP requests or runtime errors. Decision links focused their evidence chart and protected modules stayed unavailable. Tested all three languages at desktop and 390px viewport for horizontal overflow.
- User-provided original workbook and API response remain private, and no simulated records are persisted or distributed as official data.

## Limitations
- Government source verification, regional stock and demand feeds, production authentication and deployment remain open. No Docker or live remote validation this sprint.
- Actual price comparisons are disabled; the display is research decision support, not operational enforcement.
- Local commit and ZIP; no remote repository push.
