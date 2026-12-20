"""Verify the Analyst can create only synthetic inputs, not ingest or seed/review."""
import os
from playwright.sync_api import sync_playwright,expect
URL=os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173')
ANALYST=os.environ['INGEST_ANALYST_TOKEN']
with sync_playwright() as p:
    opt={'headless':True,'args':['--no-sandbox']}
    if os.getenv('CHROMIUM_EXECUTABLE'):opt['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
    browser=p.chromium.launch(**opt);page=browser.new_page(viewport={'width':1440,'height':1000})
    page.set_default_timeout(15000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(URL)
    page.get_by_role('button',name='More pages',exact=True).click()
    page.get_by_role('button',name='Import Center',exact=True).click()
    page.get_by_label('Role token').fill(ANALYST)
    page.get_by_role('button',name='Refresh batches').click()
    expect(page.get_by_text('Access: Analyst',exact=True)).to_be_visible()
    expect(page.get_by_role('button',name='Archive & stage')).to_be_disabled()
    page.get_by_role('button',name='PharmaWatch',exact=True).click()
    page.get_by_role('button',name='Load supply workspace').click()
    guide=page.get_by_role('dialog',name='Which medicines are at risk of becoming unavailable, where, and why?')
    expect(guide).to_be_visible()
    guide.get_by_role('button',name='Got it').click()
    expect(page.get_by_text('Access: Analyst',exact=True)).to_be_visible()
    expect(page.get_by_role('button',name='Load synthetic scenarios')).to_have_count(0)
    page.get_by_role('button',name='Run a simulated scenario',exact=True).click()
    page.get_by_label('I confirm these are invented inventory inputs').check()
    page.get_by_role('button',name='Calculate and save scenario').click()
    expect(page.get_by_text('Synthetic scenario saved.')).to_be_visible()
    page.get_by_role('button',name='PharmaGuard',exact=True).click()
    page.get_by_role('button',name='Load price workspace').click()
    guide=page.get_by_role('dialog',name='Which pharmacies may be selling medicines above permitted prices, and which cases deserve investigation first?')
    expect(guide).to_be_visible()
    guide.get_by_role('button',name='Got it').click()
    expect(page.get_by_text('Access: Analyst',exact=True)).to_be_visible()
    expect(page.get_by_role('button',name='Load synthetic examples')).to_have_count(0)
    page.get_by_role('button',name='New synthetic observation',exact=True).click()
    page.get_by_label('I confirm this is an invented observation').check()
    page.get_by_role('button',name='Evaluate and save observation').click()
    expect(page.get_by_text('Synthetic observation saved and evaluated.')).to_be_visible()
    expect(page.get_by_role('button',name='Save synthetic review')).to_have_count(0)
    assert not errors,errors
    browser.close()
    print('PASS: Analyst manual synthetic scenario and observation, no seed, import or review controls; no browser errors.')
