"""Run against a fresh local app and authorized test workbook. Never run against production."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
URL=os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173')
WORKBOOK=Path(os.environ['TEST_REFERENCE_WORKBOOK'])
ADMIN=os.environ['INGEST_ADMIN_TOKEN']
REVIEW=os.environ['INGEST_REVIEWER_TOKEN']
with sync_playwright() as p:
    options={'headless':True,'args':['--no-sandbox']}
    if os.getenv('CHROMIUM_EXECUTABLE'): options['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
    browser=p.chromium.launch(**options)
    page=browser.new_page(viewport={'width':1440,'height':1000})
    page.set_default_timeout(12000)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(URL)
    page.get_by_role('button',name='More pages',exact=True).click()
    page.get_by_role('button',name='Import Center').click()
    page.get_by_label('Role token').fill(ADMIN)
    page.get_by_role('button',name='Refresh batches').click()
    expect(page.get_by_text('Access: DataAdmin',exact=True)).to_be_visible()
    page.get_by_label('File',exact=True).set_input_files(str(WORKBOOK))
    page.get_by_label('I am authorized').check()
    page.get_by_role('button',name='Archive & stage').click()
    expect(page.get_by_text('Upload archived. Inspect validation results.')).to_be_visible(timeout=30000)
    page.get_by_role('button',name='Confirm validation').click()
    expect(page.get_by_text('Batch action completed: validate')).to_be_visible()
    page.get_by_role('button',name='Medicine Catalogue').click()
    page.get_by_role('button',name='Load snapshots').click()
    page.get_by_label('MPA snapshot').select_option(index=1)
    page.get_by_role('button',name='Build research index').click()
    expect(page.get_by_text('Research index ready. No operational prices have been promoted.')).to_be_visible(timeout=30000)
    expect(page.get_by_text('1–50 of 12,879',exact=True)).to_be_visible()
    page.get_by_label('Data quality').select_option('missing_pharm_id')
    page.get_by_role('button',name='Search records').click()
    expect(page.get_by_text('1–50 of 179',exact=True)).to_be_visible()
    page.get_by_role('button',name='Next',exact=True).click()
    expect(page.get_by_text('51–100 of 179',exact=True)).to_be_visible()
    page.get_by_role('button',name='Clear filters').click()
    page.get_by_label('Exact package ID').fill('819')
    page.get_by_role('button',name='Search records').click()
    expect(page.get_by_text('1–1 of 1',exact=True)).to_be_visible()
    page.get_by_role('button',name='View row 1',exact=True).click()
    expect(page.get_by_role('heading',name='Exact package-ID history')).to_be_visible()
    expect(page.get_by_text('same source fields unverified',exact=True)).to_be_visible()
    page.get_by_label('Role token').fill(REVIEW)
    page.get_by_role('button',name='Load snapshots').click()
    page.get_by_label('MPA snapshot').select_option(index=1)
    page.get_by_role('button',name='View row 1',exact=True).click()
    page.get_by_label('Review note').fill('Test research review of unverified source')
    page.get_by_label('I acknowledge the source').check()
    page.get_by_role('button',name='Mark research reviewed').click()
    expect(page.get_by_text('Research review saved. Verification and operational eligibility are unchanged.')).to_be_visible()
    expect(page.get_by_text('research reviewed · Reviewer',exact=True)).to_be_visible()
    assert not errors,errors
    if os.getenv('SMOKE_SCREENSHOT'): page.screenshot(path=os.environ['SMOKE_SCREENSHOT'],full_page=True)
    print('PASS: actual workbook upload, validation, index, 12,879-row count, missing-ID filtering, pagination, exact lookup, provenance/history and role-gated persistent review. No page errors.')
    browser.close()
