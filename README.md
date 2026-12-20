# Pharma Intelligence Platform

**v0.13.0 — local decision-support prototype, not a production or enforcement system.**

PharmaGuard demonstrates price-review workflows using invented observations.
PharmaWatch separates reviewed, independently unverified aggregate trade
records from invented inventory scenarios. A research catalogue, reconciliation,
source ingestion, governance registry and immutable evidence reports support both.

## Launch locally

Prerequisites: Docker Engine with Compose v2, Python 3 for secret generation,
network access to container and dependency registries.

```sh
python3 scripts/init-env.py
docker compose up --build -d --wait
python3 scripts/check-health.py
```

- UI: http://localhost:5173
- API docs (local only): http://localhost:8000/docs
- Health/readiness: http://localhost:5173/health and /ready
- Choose English, O‘zbekcha or Русский in the top toolbar. Core navigation,
  headings, workflow controls and key warnings are translated; remaining
  detailed descriptions, API messages, evidence fields, exports and some
  options remain in English. Locale preference is stored locally, role token
  stays in memory only.

### Try the full demo

Choose **Try Full Demo** on the overview to explore all nine pages without
entering a role token. Each visit starts with a fresh copy of 65 invented
price observations, 48 inventory scenarios, 10 catalogue rows, a research
comparison and 20 annual trade records across five years. Try reviewing a price, saving a scenario,
staging the supplied example in Import Center or downloading a report.
Use invented notes only. Personal file uploads are disabled in the demo.

**Exit demo** returns to the overview and private sign-in. Refreshing the
page also starts over. Each session expires after 30 minutes even if the
browser disconnects. Downloaded reports stay on the visitor's device.

The API keeps a random session key in memory and an isolated SQLite file in
temporary storage for each visitor. The browser holds the key in memory only.
The current single-worker implementation allows 24 concurrent visits and
discards sessions on API restart. It requires the running API. The standalone
HTML preview remains overview-only.

### Private workspace

Open your generated private `.env` **locally** to obtain a role token. Never
commit, paste, screenshot or share the credentials. DataAdmin imports and
indexes authorized data; Reviewer approves and reviews; Analyst creates
invented scenarios/observations; ExecutiveViewer reads dashboards and reports.

This is a loopback-only deployment. For a remote staging demo, use an
authorized host and SSH forwarding as documented in the deployment runbook;
do not expose shared role-token services directly to the public Internet.

## Publish the synthetic demo on Render and GitHub Pages

1. Create **one** free Render Web Service linked to `alimukhammad/pharm-platform`.
   Choose `main`, Docker, root directory `backend`, health check `/ready` and
   instance type **Free**. Set `APP_MODE=public_demo`. Leave the Docker command
   at its default. Alternatively, use the [Render Blueprint](render.yaml) to
   create the same service. No database, disk, private tokens or .env file are needed.
2. Check `https://<service>.onrender.com/ready` for `"mode":"public_demo"`.
   This mode builds the sample database, rejects role tokens and disables personal uploads.
   Keep one worker and one instance. Visits reset on backend sleep or restart.
3. Open **Settings → Pages** in GitHub and set the source to **GitHub Actions**.
   Under **Settings → Secrets and variables → Actions → Variables**, add a repository
   variable named `VITE_API_BASE_URL` containing the HTTPS service origin only,
   such as `https://<service>.onrender.com`. Omit the trailing slash and `/ready`.
   This value is visible in the browser.
4. Run **Actions → Publish demo to GitHub Pages → Run workflow** on `main`.
   The workflow skips publishing until the variable exists and checks the API
   before each build. Future pushes to `main` that edit the frontend also publish.
5. Open [the demo](https://alimukhammad.github.io/pharm-platform/), start a visit,
   inspect a case, then exit and confirm a new visit starts with fresh examples.
   For a custom domain, configure GitHub Pages and DNS, enable HTTPS and set
   `ALLOWED_ORIGINS` on Render to a comma-separated list of exact frontend origins,
   for example `https://alimukhammad.github.io,https://demo.example.org`.

## Sprint 13 — decision priorities and violet visual identity

The overview opens with a no-login, **invented** visual preview. Explore 14
real administrative map shapes, region selection/zoom, animated metrics,
trade measures and ingestion chart toggles. Select one of three decision priorities —
price monitoring, supply resilience, or evidence quality — to inspect the evidence
and recommended next step. Preview values never enter the API,
database or exports. Enter a local role token to load protected workspace
evidence; the map remains neutral in both modes because no region-level evidence is
available. Violet map highlighting means selection only, never regional risk. Missing values/years are not zero. See [map attribution](frontend/src/dashboard/data/README.md).

For a standalone file demo (only the public illustrative overview; protected
modules disabled), build the frontend and inline the JavaScript/CSS/fonts:

```sh
(cd frontend && npm ci && npm run build)
python3 scripts/build-offline-demo.py Pharm-Platform-Hackathon-Demo.html
```

Open the HTML in a modern browser; no API or network is required for the preview.
Full functionality requires the local deployment above.

## Demo

Read [Government demonstration guide](project/GOVERNMENT_DEMO.md).
With a disposable database and the API running, run:

```sh
python3 scripts/seed-demo.py
```

Enter the local DataAdmin role token when prompted. The command seeds only
invented guard and inventory examples. It does not create official registry
records or fabricated national trade data. Authorized source imports are separate.

For a larger example, run `python3 scripts/seed-demo.py --expanded`. This includes
the standard examples plus six months of prices for two demo packs across three
demo regions and 27 scenarios that vary delivery time. A fresh demo will have
47 price observations and 30 supply scenarios. Rerunning either command skips
existing examples and preserves review decisions.

To see stored examples, enter your local viewer token and select **Load executive
dashboard**, **Load price workspace** in PharmaGuard, or **Load supply workspace**
in PharmaWatch. The public preview uses separate illustrative values.

## Source data

No external fetcher is enabled. Upload authorized source files in Import Center
or use the checksum-checked, offline [connector contract](project/CONNECTOR_GUIDE.md).
The three adapters accept MPA CSV/XLSX/XLSM, State Register CSV/XLSX/XLSM/ZIP
and Comtrade annual trade JSON. Publication date is not price effective date.
A missing date, unknown scope, inconsistent dimensions or absent approved
identity prevents operational price comparison. Neither role review nor a
checksum independently establishes authenticity.

No user-provided data, local DB, tokens, private workbook, raw archives or
actual API response are distributed in the public repository. The fabricated
Comtrade fixture is test-only, rejected by the local release parser. Test
mode is for disposable QA and is not accepted by the strict deployment.

## Repository structure

```text
backend/
  app/               FastAPI, role boundary, adapters, review, reports, operations
  app/migrations/    Immutable migration history plus additive indexes
  tests/             SQLite and PostgreSQL regression suite
frontend/
  src/               React / TypeScript workspace, translation dictionary
  tests/             Chromium functional workflows
infra/               PostgreSQL base schema
scripts/             Secret generation, health, backups, restore, demo and QA
project/             Evidence/source registers, acceptance gates, runbooks
.github/workflows/   Automated build, regression, browser and Compose checks
```

## Test locally

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements-dev.txt playwright
python -m playwright install chromium
(cd backend && PYTHONPATH=. python tests/run_all.py)
(cd frontend && npm ci && npm run build)
bash scripts/run-browser-tests.sh
```

Optional private QA input: set `TEST_REFERENCE_WORKBOOK` to the authorized
original regression workbook outside the repo. The PostgreSQL suite creates
and drops disposable databases; only set `TEST_POSTGRES_URL` to an isolated
test server where database creation is authorized; never a live server.

## Remaining gates

Verified government access, source rights, cadence and operational medicine
identity; individually authenticated authorization/SSO, least-privilege
database users, hosted TLS, vulnerability and load testing, independent
accessibility and localization review, actual infrastructure deployment,
backup drills, stakeholder UAT and approval are not complete. See
[requirements acceptance](project/REQUIREMENTS_ACCEPTANCE.md),
[release operations](project/RELEASE_RUNBOOK.md) and
[Sprint 13 release notes](project/SPRINT_13.md), [Sprint 12 release notes](project/SPRINT_12.md) and [Sprint 11 notes](project/SPRINT_11.md).
