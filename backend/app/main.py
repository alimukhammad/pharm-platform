from datetime import datetime, timezone
import os
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from .requirements_registry import REQUIREMENTS, SOURCE_NOTES
from .security import LocalBoundary, origins, public_demo
from .staging_store import Store
from .operations import OperationalMetrics, router as operations_router

app = FastAPI(title="Pharma Intelligence Platform API", version="0.13.0", description="Local decision-support prototype. Public source data remains unverified; synthetic evidence stays separate.",
              openapi_url=None if public_demo() else "/openapi.json")
app.add_middleware(LocalBoundary)
app.add_middleware(OperationalMetrics)
app.add_middleware(CORSMiddleware, allow_origins=origins(), allow_credentials=False, allow_methods=["GET","POST","PATCH","OPTIONS"], allow_headers=["Authorization","Content-Type"], expose_headers=["Content-Disposition"])

@app.exception_handler(RequestValidationError)
async def invalid_request(request:Request,exc:RequestValidationError):
    # Do not echo untrusted values, body fragments, reviewer notes or tokens.
    detail=[{'loc':e['loc'] if e['type']!='extra_forbidden' else ('body',),'type':e['type'],'msg':'Invalid request field'} for e in exc.errors()]
    return JSONResponse(status_code=422,content={'detail':detail})

@app.exception_handler(Exception)
async def unexpected(request:Request,exc:Exception):
    return JSONResponse(status_code=500,content={'detail':'Internal error; contact the administrator'},headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

SOURCES = [
 {"id":"mpa-portal","name":"Agency Medpharm portal","url":"https://mpa.uz/en","access_type":"public_html","status":"unverified","enabled":False,"last_fetched":None,"note":"Portal indicators; backend/API access and dynamic counts require verification."},
 {"id":"mpa-reference-prices","name":"Agency reference-price registry","url":"https://mpa.uz/en/reference-prices","access_type":"public_html","status":"unverified","enabled":False,"last_fetched":None,"note":"Export/API and reuse terms require Week-1 verification."},
 {"id":"state-register","name":"State Register of Medicines","url":"https://old.uzpharm-control.uz/en/pages/state-register-of-medicines-and-medical-products","access_type":"public_file","status":"unverified","enabled":False,"last_fetched":None,"note":"Excel archive; verify latest supplement, schema and licensing."},
 {"id":"un-comtrade","name":"UN Comtrade API — HS 3004","url":"https://comtrade.un.org/en/api-docs","access_type":"public_api","status":"unverified","enabled":False,"last_fetched":None,"note":"Preview limit; aggregate trade only, not SKU inventory."},
 {"id":"wits-hs3004","name":"WITS / Comtrade Uzbekistan HS 3004 2025","url":"https://wits.worldbank.org/trade/comtrade/en/country/UZB/year/2025/tradeflow/Imports/partner/ALL/product/3004","access_type":"public_html","status":"reference_only","enabled":False,"last_fetched":None,"note":"Published aggregate and partner breakdown; reproduce from source before promotion."},
 {"id":"stat-uz-imports","name":"National Statistics Committee — imports","url":"https://stat.uz/en/press-center/news-of-committee/70716-tibbijot-va-farmatsevtika-ma-sulotlari-importi-1-3-mlrd-dollarga-etdi-4","access_type":"public_html","status":"reference_only","enabled":False,"last_fetched":None,"note":"Published statistical release; structured endpoint not verified."},
 {"id":"stat-uz-production","name":"National Statistics Committee — production","url":"https://stat.uz/en/press-center/news-of-committee/70549-zbekistonda-farmatsevtika-ma-sulotlari-ishlab-chi-arish-azhmi-24-9-foizga-oshdi-4","access_type":"public_html","status":"reference_only","enabled":False,"last_fetched":None,"note":"Published statistical release; structured endpoint not verified."},
 {"id":"lex-regulation-3735","name":"Reference-price regulation No. 3735","url":"https://www.lex.uz/en/docs/7952213","access_type":"public_html","status":"reference_only","enabled":False,"last_fetched":None,"note":"Legal text; human-reviewed effective dates and dimensions, not an API."},
 {"id":"competition-notice","name":"Competition Committee pricing notice","url":"https://raqobat.gov.uz/raqobat-qomitasi-dori-vositalarini-belgilangan-narxdan-yuqori-narxda-sotayotgan-respublika-hududidagi-barcha-chakana-dorixonalarni-ogohlantiradi/","access_type":"public_html","status":"reference_only","enabled":False,"last_fetched":None,"note":"Historical enforcement notice, not live case data."},
 {"id":"dhp-fhir","name":"Digital Health Platform FHIR API","url":"https://dhp.uz/fhir/core/0.11.0/en/api-access.html","access_type":"authenticated_api","status":"excluded","enabled":False,"last_fetched":None,"note":"OAuth 2.0/client registration required; excluded absent explicit authorization."},
 {"id":"open-data-portal","name":"Uzbekistan Open Data Portal","url":"https://data.egov.uz/","access_type":"public_html","status":"unverified","enabled":False,"last_fetched":None,"note":"Dataset-level license, freshness and download/API verification required."},
 {"id":"historical-medicine-dataset","name":"Historical medicine dataset","url":"https://olddata.gov.uz/en/datasets/5430","access_type":"public_html","status":"stale","enabled":False,"last_fetched":None,"note":"Last modified June 2021 per register; not authoritative for current registry."},
 {"id":"farma-procurement","name":"Farma procurement platform discussion","url":"https://pharm.gov.uz/en/press-service/news/farma-uzex-uz-elektron-platformasini-joriy-etish-masalalari-muhokama-etildi","access_type":"public_html","status":"out_of_scope","enabled":False,"last_fetched":None,"note":"Existing government procurement initiative; do not duplicate marketplace."},
]
@app.get("/health")
def health():
    return {"status":"ok","service":"pharma-intelligence-api","time":datetime.now(timezone.utc).isoformat()}

@app.get("/api/v1/sources")
def list_sources(): return {"items":SOURCES,"count":len(SOURCES),"notice":"Access and licensing are not yet verified; connectors remain disabled.","evidence_notes":SOURCE_NOTES}

@app.get("/api/v1/requirements")
def list_requirements(module: str | None = None, evidence_status: str | None = None):
    items = REQUIREMENTS
    if module:
        items = [r for r in items if r["module"].lower() == module.lower()]
    if evidence_status:
        items = [r for r in items if r["evidence_status"] == evidence_status]
    return {"items": items, "count": len(items), "notice": "Requirements are traceable to public Uzbekistan sources. They are not a substitute for legal review."}

@app.get("/ready")
def ready():
    # Read-only health probe; no database credentials, row contents or error internals.
    try:
        if public_demo():
            from .demo_data import template
            template()  # Build and validate the cached synthetic database once.
            return {"status":"ready","mode":"public_demo"}
        result=Store(os.getenv('DATABASE_URL','')).readiness()
        if not result['current']:raise RuntimeError('Pending migrations')
        return {"status":"ready","schema":result}
    except Exception:
        raise HTTPException(503,"Database or schema not ready")

# Former stateless routes are retired by LocalBoundary before parsing/request work.
# No live user-facing path invokes the original unbounded preview parser.

# Sprint 04 persistent ingestion is isolated from legacy synthetic/demo workflows.
from .staging_api import router as staging_router
app.include_router(staging_router)

from .catalogue_api import router as catalogue_router
app.include_router(catalogue_router)

from .reconciliation_api import router as reconciliation_router
app.include_router(reconciliation_router)

from .guard_api import router as guard_router
app.include_router(guard_router)

from .watch_api import router as watch_router
app.include_router(watch_router)

from .executive_api import router as executive_router
app.include_router(executive_router)

app.include_router(operations_router)

from .demo_sessions import router as demo_router
app.include_router(demo_router)
