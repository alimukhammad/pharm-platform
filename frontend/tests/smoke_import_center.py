from navigation import navigate_to
from playwright.sync_api import sync_playwright, expect
from pathlib import Path
import os
root=Path(__file__).resolve().parents[2]
# Run against a fresh disposable database and configured local role tokens.
admin=os.environ['SMOKE_ADMIN_TOKEN']
reviewer=os.environ['SMOKE_REVIEWER_TOKEN']
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.getenv('SMOKE_CHROMIUM') or None,headless=True,args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1440,'height':1000})
 errors=[]
 page.set_default_timeout(8000)
 page.on('pageerror',lambda error:errors.append(str(error)))
 page.goto(os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173'))
 navigate_to(page, 'Import Center')
 expect(page.get_by_role('heading',name='Import Center')).to_be_visible()
 page.get_by_label('Role token').fill(admin)
 page.get_by_role('button',name='Refresh batches').click()
 expect(page.get_by_text('Access: DataAdmin',exact=True)).to_be_visible()
 page.get_by_label('Source',exact=True).select_option('un-comtrade')
 page.get_by_label('File',exact=True).set_input_files(str(root/'project/fixtures/comtrade-test-only.json'))
 page.get_by_label('I am authorized').check()
 page.get_by_role('button',name='Archive & stage').click()
 expect(page.get_by_text('Upload archived. Inspect validation results.')).to_be_visible(timeout=15000)
 expect(page.get_by_text('not_directly_reported')).to_be_visible()
 page.get_by_role('button',name='Confirm validation').click()
 expect(page.get_by_text('Batch action completed: validate')).to_be_visible()
 page.get_by_label('Role token').fill(reviewer)
 page.get_by_role('button',name='Refresh batches').click()
 page.get_by_role('button',name='Inspect',exact=True).click()
 page.get_by_label('Reviewer note').fill('Test only: reviewed supplied JSON, limitations and intended use')
 page.get_by_label('I reviewed provenance').check()
 page.get_by_role('button',name='Approve for review').click()
 expect(page.get_by_text('Batch action completed: approve')).to_be_visible()
 page.get_by_role('button',name='Promote aggregate trade').click()
 expect(page.get_by_text('Batch action completed: promote')).to_be_visible()
 page.get_by_label('Role token').fill(os.environ['INGEST_VIEWER_TOKEN'])
 page.get_by_role('button',name='Refresh batches').click()
 expect(page.get_by_text('Access: ExecutiveViewer',exact=True)).to_be_visible()
 expect(page.get_by_role('button',name='Archive & stage')).to_be_disabled()
 page.get_by_role('button',name='Inspect',exact=True).click()
 expect(page.get_by_text('promoted',exact=True).first).to_be_visible()
 expect(page.get_by_role('button',name='Promote aggregate trade')).to_have_count(0)
 expect(page.get_by_text('Test only: reviewed supplied JSON, limitations and intended use',exact=False)).to_have_count(0)
 if os.getenv('SMOKE_SCREENSHOT'): page.screenshot(path=os.environ['SMOKE_SCREENSHOT'],full_page=True)
 navigate_to(page, 'PharmaWatch')
 page.get_by_role('button',name='Load supply workspace').click()
 guide=page.get_by_role('dialog',name='Which medicines are at risk of becoming unavailable, where, and why?')
 expect(guide).to_be_visible()
 guide.get_by_role('button',name='Got it').click()
 page.get_by_role('button',name='Trade',exact=True).click()
 expect(page.get_by_text('1,234,567.0',exact=True)).to_be_visible()
 assert not errors,errors
 print('Browser smoke PASS: upload, validate, switch token, approve, promote, executive metadata without reviewer notes or write controls, PharmaWatch read; no page errors.')
 browser.close()
