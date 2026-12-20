"""Browser smoke test with deliberately synthetic data against a fresh local DB."""
import os
from playwright.sync_api import sync_playwright, expect
URL=os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173')
API=os.getenv('SMOKE_API_URL','http://127.0.0.1:8000')
ADMIN=os.environ['INGEST_ADMIN_TOKEN']
REVIEW=os.environ['INGEST_REVIEWER_TOKEN']
MPA='Pharm ID,Торговая марка,МНН,Производитель,Упаковка ЛП,Номер регистрации,Валюта,Предельная цена (*для отечественных производителей НДС включен в предельную цену),Оптовая цена (с НДС),Розничная цена UZS (с НДС),ИД упаковки,valid from,valid to\nDEMO-PH,Demo medicine,Demo INN,Demo maker,10 tablets,DEMO-REG,Доллар США,1.25,20000,24000,DEMO-PACK,2026-01-01,2026-12-31\n'
STATE='Pharm ID,Package ID,Product,INN,Manufacturer,Pack description,Registration number\nDEMO-PH,DEMO-PACK,Demo medicine,Demo INN,Demo maker,10 tablets,DEMO-REG\n'
with sync_playwright() as p:
    opt={'headless':True,'args':['--no-sandbox']}
    if os.getenv('CHROMIUM_EXECUTABLE'):opt['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
    browser=p.chromium.launch(**opt)
    page=browser.new_page(viewport={'width':1440,'height':1000})
    page.set_default_timeout(15000)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    # Seed only synthetic snapshots via real local API; then exercise browser workflow.
    req=p.request.new_context(base_url=API,extra_http_headers={'Authorization':'Bearer '+ADMIN})
    for source,name,csv in [('mpa-reference-prices','SYNTHETIC-MPA.csv',MPA),('state-register','SYNTHETIC-STATE.csv',STATE)]:
        r=req.post('/api/v1/ingestion/batches',multipart={'source_id':source,'authorized_use':'true','file':{'name':name,'mimeType':'text/csv','buffer':csv.encode()}})
        assert r.ok,r.text()
        batch=r.json()['id']
        r=req.post('/api/v1/ingestion/batches/'+batch+'/validate',data={'note':'Synthetic test only','acknowledge':True})
        assert r.ok,r.text()
        if source=='mpa-reference-prices':
            r=req.post('/api/v1/catalogue/snapshots/'+batch+'/index')
            assert r.ok,r.text()
    page.goto(URL)
    page.get_by_role('button',name='More pages',exact=True).click()
    page.get_by_role('button',name='Reconciliation',exact=True).click()
    page.get_by_label('Role token').fill(ADMIN)
    page.get_by_role('button',name='Load sources and runs').click()
    page.get_by_label('MPA snapshot').select_option(index=1)
    page.get_by_label('State Register snapshot').select_option(index=1)
    page.get_by_role('button',name='Run research reconciliation').click()
    expect(page.get_by_text('Research comparison completed.')).to_be_visible()
    expect(page.get_by_text('1–1 of 1',exact=True)).to_be_visible()
    page.get_by_role('button',name='Inspect row 1').click()
    expect(page.get_by_role('heading',name='Match explanation')).to_be_visible()
    expect(page.get_by_text('dual id and available attributes equal unverified',exact=True)).to_be_visible()
    page.get_by_label('Role token').fill(REVIEW)
    page.get_by_role('button',name='Load sources and runs').click()
    page.get_by_label('Reconciliation run').select_option(index=1)
    page.get_by_role('button',name='Inspect row 1').click()
    page.get_by_label('Review note').fill('Synthetic fixture research comparison reviewed')
    page.get_by_label('I acknowledge that this is only a research link').check()
    page.get_by_role('button',name='Confirm research link').click()
    expect(page.get_by_text('Research decision saved. Operational eligibility remains blocked.')).to_be_visible()
    page.get_by_label('Observation date').fill('2026-06-01')
    page.get_by_role('button',name='Check price readiness').click()
    expect(page.get_by_text('Operational price comparison blocked',exact=True)).to_be_visible()
    expect(page.get_by_text('Source files and terms are not independently verified',exact=True)).to_be_visible()
    assert not errors,errors
    browser.close()
    print('PASS: synthetic source seed through ingestion API, browser run creation, evidence comparison, role change, research review, price readiness fail-closed; no browser page errors.')
