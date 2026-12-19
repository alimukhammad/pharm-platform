# Government demonstration — decision support, not enforcement

Audience: agency leadership and technical/data governance stakeholders.
Duration: approximately 8 minutes. Run in a disposable local workspace.

## Preparation
- Launch per README, verify health and readiness, choose language.
- Generate private role credentials; never show or transmit them in slides.
- Seed only the synthetic modules using `python3 scripts/seed-demo.py`.
- Optionally import authorized independently unverified source files from an
  approved private location. Never upload the test-only trade fixture into a
  demo or actual workspace. Do not disclose original bytes without permission.

## Presentation flow
1. Open the animated public overview (or standalone HTML). Select a decision priority (price monitoring, supply resilience or evidence quality).
   Read the stated limitation and recommended next step, then follow the chart evidence.
   Select a province on the geographic map, zoom/reset and switch the trade unit.
   Explicitly point out that preview numeric data are invented; the map is
   geography only, with violet highlighting for the selected region and no risk score.
   Then in the running full application switch to ExecutiveViewer and load
   stored evidence. Real records replace preview charts; the neutral map
   means regional evidence is unavailable, not that regional risk is low.
2. Data & Sources: show traceable source register; explain missing verification
   and no automatic source retrieval.
3. Import Center (DataAdmin): demonstrate approved-file validation, original
   archive, checksum, date and row-level issues; switch Reviewer for decisions.
   Use the catalogue only if authorized source rows are available.
4. PharmaGuard: inspect invented price-review candidates and blocked comparisons.
   These do not identify actual price breaches, pharmacies or legal findings.
5. PharmaWatch: show invented cover-day and gap scenarios. If reviewed aggregate
   trade is available, distinguish it from inventory; do not infer shortages.
6. Reports: export a synthetic scenario report and show evidence classification,
   checksum and caveats. Do not distribute without approval.
7. Administration: show roles and protected operational status; clarify that
   local role tokens are not SSO. Demonstrate English/Uzbek/Russian switch.

## Acceptance questions
- Are source ownership, permitted use, schemas and publication cadence known?
- Is price effective-period and product presentation matching sufficient?
- Which data quality corrections and human review roles are required?
- What individual identity, logging, retention and hosting policies apply?
- Which views and language terms need official translation review?
- What pilot acceptance and performance thresholds will agency staff approve?

No live violations, stock shortages, legal determinations, current medicine
register or independently verified trade feed are claimed. Missing data
remain unavailable rather than estimated.
