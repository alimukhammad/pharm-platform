"""Exercise persisted executive dashboard and real CSV/JSON browser downloads."""
import csv,io,json,os
from pathlib import Path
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
    content=(ROOT/'project/fixtures/comtrade-test-only.json').read_bytes()
    r=admin.post('/api/v1/ingestion/batches',multipart={'source_id':'un-comtrade','authorized_use':'true','file':{'name':'comtrade-test-only.json','mimeType':'application/json','buffer':content}})
    assert r.ok,r.text();bid=r.json()['id']
    if r.json()['status']!='promoted':
        for state,client in [('validate',admin),('approve',reviewer),('promote',reviewer)]:
            r=client.post('/api/v1/ingestion/batches/'+bid+'/'+state,data={'note':'Test only: source response and limitations acknowledged','acknowledge':True})
            assert r.ok,r.text()
    for path in ['/api/v1/guard/demo/seed','/api/v1/watch/demo/seed']:
        r=admin.post(path);assert r.ok,r.text()
    browser=p.chromium.launch(**opt);page=browser.new_page(viewport={'width':1440,'height':1050},accept_downloads=True)
    page.set_default_timeout(15000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(URL)
    page.get_by_label('Role token').fill(VIEW)
    page.get_by_role('button',name='Load executive dashboard').click()
    expect(page.get_by_text('1,234,567.0',exact=True)).to_be_visible()
    expect(page.get_by_text('12,345.678',exact=True)).to_be_visible()
    expect(page.get_by_role('heading',name='Synthetic demonstration activity')).to_be_visible()
    expect(page.get_by_text('Reported: false',exact=False)).to_be_visible()
    page.get_by_role('button',name='Prepare report').click()
    page.get_by_role('button',name='Load report workspace').click()
    page.get_by_label('Report type').select_option('trade')
    page.get_by_label('Reviewed trade scope').select_option('0')
    page.get_by_role('button',name='Generate report').click()
    expect(page.get_by_text('Report snapshot saved.')).to_be_visible()
    expect(page.get_by_text('Payload SHA-256:',exact=False)).to_be_visible()
    with page.expect_download() as dl:page.get_by_role('button',name='Download JSON').click()
    data=json.loads(Path(dl.value.path()).read_text())
    assert data['payload']['rows'][0]['value_usd']=='1234567.0'
    assert data['data_class']=='user_supplied_public_source_unverified'
    with page.expect_download() as dl:page.get_by_role('button',name='Download CSV').click()
    rows=list(csv.DictReader(io.StringIO(Path(dl.value.path()).read_text(encoding='utf-8-sig'))))
    assert len(rows)==1 and rows[0]['weight_kg']=='12345.678'
    page.reload()
    page.get_by_role('button',name='More pages',exact=True).click()
    page.get_by_role('button',name='Reports',exact=True).click()
    page.get_by_label('Role token').fill(VIEW)
    page.get_by_role('button',name='Load report workspace').click()
    page.get_by_role('button',name='Open report').first.click()
    expect(page.get_by_text(data['payload_sha256'],exact=False)).to_be_visible()
    page.get_by_label('Role token').fill('invalid-token')
    expect(page.get_by_text(data['payload_sha256'],exact=False)).to_have_count(0)
    page.get_by_role('button',name='Load report workspace').click()
    expect(page.get_by_role('alert')).to_contain_text('Configure a unique role token')
    assert not errors,errors
    browser.close()
    print('PASS: persisted executive dashboard, test-only aggregate trade evidence, separate synthetic indicators, scoped report, JSON and CSV browser downloads, reloaded history, invalid-token refusal and cleared preview; no browser errors.')
