"""Run against fresh local DB after smoke_import_center.py or seed supplied response with API.
Test-only fabricated trade fixture; inventory inputs are invented."""
import os
from pathlib import Path
from navigation import navigate_to
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
URL=os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173')
API=os.getenv('SMOKE_API_URL','http://127.0.0.1:8000')
ADMIN=os.environ['INGEST_ADMIN_TOKEN'];REVIEW=os.environ['INGEST_REVIEWER_TOKEN'];VIEW=os.environ['INGEST_VIEWER_TOKEN']
with sync_playwright() as p:
    opt={'headless':True,'args':['--no-sandbox']}
    if os.getenv('CHROMIUM_EXECUTABLE'):opt['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
    admin=p.request.new_context(base_url=API,extra_http_headers={'Authorization':'Bearer '+ADMIN})
    reviewer=p.request.new_context(base_url=API,extra_http_headers={'Authorization':'Bearer '+REVIEW})
    dims=admin.get('/api/v1/watch/trade/dimensions');assert dims.ok,dims.text()
    if dims.json()['count']==0:
        content=(ROOT/'project/fixtures/comtrade-test-only.json').read_bytes()
        r=admin.post('/api/v1/ingestion/batches',multipart={'source_id':'un-comtrade','authorized_use':'true','file':{'name':'comtrade-test-only.json','mimeType':'application/json','buffer':content}})
        assert r.ok,r.text();bid=r.json()['id']
        for state,client in [('validate',admin),('approve',reviewer),('promote',reviewer)]:
            r=client.post('/api/v1/ingestion/batches/'+bid+'/'+state,data={'note':'Test only: reviewed response and limitations','acknowledge':True})
            assert r.ok,r.text()
    browser=p.chromium.launch(**opt);page=browser.new_page(viewport={'width':1440,'height':1000})
    page.set_default_timeout(15000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(URL)
    navigate_to(page, 'PharmaWatch')
    page.get_by_label('Role token').fill(ADMIN)
    page.get_by_label('Role token').press('Enter')
    guide=page.get_by_role('dialog',name='Which medicines are at risk of becoming unavailable, where, and why?')
    expect(guide).to_be_visible()
    expect(guide).to_contain_text('Inspect scenario')
    expect(guide).to_contain_text('4-day gap')
    guide.get_by_role('button',name='Got it').click()
    page.get_by_role('button',name='Trade',exact=True).click()
    expect(page.get_by_text('1,234,567.0',exact=True)).to_be_visible()
    expect(page.get_by_text('12,345.678',exact=True)).to_be_visible()
    page.get_by_role('button',name='View trade evidence').click()
    expect(page.get_by_text('Source and provenance',exact=True)).to_be_visible()
    expect(page.get_by_text('user_supplied_public_source_unverified',exact=True)).to_be_visible()
    page.get_by_role('button',name='Close trade evidence').click()
    page.get_by_label('Partner scope').select_option('non_world')
    page.get_by_role('button',name='Filter trade records').click()
    expect(page.get_by_text('1,234,567.0',exact=True)).to_have_count(0)
    page.get_by_label('Partner scope').select_option('world')
    page.get_by_role('button',name='Filter trade records').click()
    expect(page.get_by_text('1,234,567.0',exact=True)).to_be_visible()
    page.get_by_role('button',name='Compare years').click()
    expect(page.get_by_text('Comparison blocked',exact=True)).to_be_visible()
    page.get_by_role('button',name='Inventory',exact=True).click()
    page.get_by_role('button',name='Load synthetic scenarios').click()
    expect(page.get_by_text('Synthetic scenarios: 3 created, 0 already present.')).to_be_visible()
    page.get_by_role('button',name='Load synthetic scenarios').click()
    expect(page.get_by_text('Synthetic scenarios: 0 created, 3 already present.')).to_be_visible()
    page.get_by_role('button',name='Run a simulated scenario',exact=True).click()
    page.get_by_label('Available units').fill('60')
    page.get_by_label('I confirm these are invented inventory inputs').check()
    page.get_by_role('button',name='Calculate and save scenario').click()
    expect(page.get_by_text('Synthetic scenario saved.')).to_be_visible()
    expect(page.get_by_role('heading',name='Scenario evidence · synthetic')).to_be_visible()
    expect(page.get_by_text('7.0000',exact=True).last).to_be_visible()
    page.reload()
    navigate_to(page, 'PharmaWatch')
    page.get_by_label('Role token').fill(VIEW)
    page.get_by_role('button',name='Load supply workspace').click()
    guide=page.get_by_role('dialog',name='Which medicines are at risk of becoming unavailable, where, and why?')
    expect(guide).to_be_visible()
    guide.get_by_role('button',name='Got it').click()
    page.get_by_label('Risk band').select_option('high')
    page.get_by_role('button',name='Filter scenarios').click()
    expect(page.get_by_text('1–2 of 2',exact=True)).to_be_visible()
    expect(page.get_by_role('button',name='Calculate and save scenario')).to_have_count(0)
    page.get_by_role('button',name='Inspect scenario').first.click()
    expect(page.get_by_role('heading',name='Formula and assumptions')).to_be_visible()
    assert not errors,errors
    browser.close()
    print('PASS: reviewed test-only Comtrade fixture, source evidence, World/non-World isolation, missing-year comparison blocked, idempotent scenario seed, simulated calculation, viewer read-only after reload; no browser page errors.')
