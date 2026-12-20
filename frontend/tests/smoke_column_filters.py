"""Check table filters with disposable test data, including a match after row 50."""
import json
import os
from pathlib import Path
from uuid import uuid4
from navigation import navigate_to
from playwright.sync_api import sync_playwright, expect

url=os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173')
api_url=os.getenv('SMOKE_API_URL','http://127.0.0.1:8000')
admin=os.environ['INGEST_ADMIN_TOKEN']
viewer=os.environ['INGEST_VIEWER_TOKEN']
reviewer=os.environ['INGEST_REVIEWER_TOKEN']

with sync_playwright() as pw:
    api=pw.request.new_context(base_url=api_url,extra_http_headers={'Authorization':'Bearer '+admin})
    review=pw.request.new_context(base_url=api_url,extra_http_headers={'Authorization':'Bearer '+reviewer})
    guard='/api/v1/guard/demo'
    watch='/api/v1/watch'
    assert api.post(guard+'/seed').ok and api.post(watch+'/demo/seed').ok
    # A later page contains the only Demo medicine B and all blocked rows.
    for i in range(51):
        obs=dict(package_id='DEMO-PACK-A',pharm_id='DEMO-PHARM-A',pack_quantity=10,observed_price=str(12000+i),
                 currency='UZS',price_basis='retail_per_pack',vat_included=True,observed_on='2026-09-01',
                 region='Demo region B',is_synthetic=True,request_id=str(uuid4()))
        assert api.post(guard+'/observations',data=obs).ok
    assert api.get(guard+'/observations',params={'columns':'{"observed":["between","9","1"]}'}).status==422
    assert api.get(guard+'/observations',params={'columns':'{"unknown":["eq","1"]}'}).status==422
    response=api.get(guard+'/observations',params={'columns':'{"variance":["blank"]}','limit':2,'offset':3}).json()
    assert response['count']==8 and len(response['items'])==2

    fixture=Path(__file__).resolve().parents[2]/'project/fixtures/comtrade-test-only.json'
    body=json.loads(fixture.read_bytes())
    body['data'].append(dict(body['data'][0],period='2024',primaryValue=1000000,netWgt=10000))
    body['count']=2
    staged=api.post('/api/v1/ingestion/batches',multipart={'source_id':'un-comtrade','authorized_use':'true',
        'file':{'name':'comtrade-test-only.json','mimeType':'application/json','buffer':json.dumps(body).encode()}})
    assert staged.ok,staged.status
    for state,client in [('validate',api),('approve',review),('promote',review)]:
        assert client.post('/api/v1/ingestion/batches/'+staged.json()['id']+'/'+state,
                           data={'note':'Test only: aggregate comparison fixtures','acknowledge':True}).ok
    options={'headless':True}
    if os.getenv('CHROMIUM_EXECUTABLE'): options['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
    browser=pw.chromium.launch(**options)
    page=browser.new_page(viewport={'width':1440,'height':1000})
    page.set_default_timeout(10000)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(url)
    def click(name):
        page.get_by_role('button',name=name,exact=True).click()
    def apply(column,condition=None,values=(),checks=()):
        click('Filter '+column)
        popup=page.get_by_role('dialog',name=column,exact=True)
        expect(popup).to_be_visible()
        if condition: popup.get_by_label('Condition').select_option(condition)
        for i,value in enumerate(values):
            popup.locator('input').nth(i).fill(value)
        for label in checks: popup.get_by_label(label,exact=True).check()
        popup.get_by_role('button',name='Apply').click()
    navigate_to(page, 'PharmaGuard')
    page.get_by_label('Role token').fill(viewer)
    click('Load price workspace')
    click('Got it')
    expect(page.get_by_text('1–50 of 62',exact=True)).to_be_visible()
    apply('Synthetic observation','contains',['medicine b'])
    expect(page.get_by_text('1–1 of 1',exact=True)).to_be_visible()
    click('Clear Synthetic observation')
    apply('Observed','between',['12000','12050'])
    expect(page.get_by_text('1–50 of 52',exact=True)).to_be_visible()
    click('Next')
    expect(page.get_by_text('51–52 of 52',exact=True)).to_be_visible()
    apply('Outcome',checks=['No exceedance'])
    expect(page.get_by_text('1–2 of 2',exact=True)).to_be_visible()
    apply('Variance','gt',['0'])
    expect(page.get_by_text('No matching rows')).to_be_visible()
    click('Clear column filters')
    apply('Reference','blank')
    expect(page.get_by_text('1–8 of 8',exact=True)).to_be_visible()
    page.get_by_role('button',name='Inspect evidence').first.click()
    apply('Result',checks=['Blocked'])
    checks=page.locator('.filter-table').last.locator('tbody tr')
    assert checks.count()>0 and all('Blocked' in r.inner_text() for r in checks.all())
    navigate_to(page, 'PharmaWatch')
    click('Load supply workspace')
    click('Got it')
    click('Trade')
    apply('Trade value (USD)','gt',['1000000'])
    expect(page.get_by_text('1–1 of 1',exact=True)).to_be_visible()
    apply('Partner','contains',['World'])
    expect(page.get_by_text('1,234,567.0',exact=True)).to_be_visible()
    click('Compare years')
    apply('Metric','contains',['weight'])
    expect(page.locator('.filter-table').nth(1).locator('tbody tr')).to_have_count(1)
    click('Inventory')
    apply('Simulated band',checks=['High','Moderate'])
    expect(page.get_by_text('1–2 of 2',exact=True)).to_be_visible()
    apply('Gap days','gte',['7'])
    expect(page.get_by_role('button',name='Inspect scenario')).to_have_count(1)
    click('Inspect scenario')
    expect(page.get_by_role('heading',name='Formula and assumptions')).to_be_visible()
    assert not errors,errors
    browser.close()
    print('PASS: five filterable tables, pagination, ranges, checkboxes, blank values, combined filters, evidence and reset.')
