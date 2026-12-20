"""Try all nine pages without a private token and check isolation across browsers."""
import json
import os
from playwright.sync_api import sync_playwright, expect

url = os.getenv('SMOKE_UI_URL', 'http://127.0.0.1:5173')
public_demo = os.getenv('SMOKE_PUBLIC_DEMO') == 'true'
with sync_playwright() as pw:
    options = {'headless':True}
    if os.getenv('CHROMIUM_EXECUTABLE'):
        options['executable_path'] = os.environ['CHROMIUM_EXECUTABLE']
    browser = pw.chromium.launch(**options)
    errors = []

    def enter(width):
        tab = browser.new_page(viewport={'width':width,'height':920}, reduced_motion='reduce')
        tab.on('pageerror', lambda e: errors.append(str(e)))
        tab.set_default_timeout(8000)
        tab.goto(url)
        if public_demo:
            expect(tab.get_by_label('Role token')).to_have_count(0)
        tab.get_by_role('button', name='Try Full Demo').click()
        expect(tab.get_by_test_id('workspace-dashboard')).to_be_visible(timeout=12000)
        expect(tab.get_by_label('Role token')).to_have_count(0)
        if width < 760:
            tab.locator('.mobile-menu').click()
        toggle = tab.get_by_role('button', name='More pages', exact=True)
        expect(toggle).to_have_attribute('aria-expanded', 'false')
        expect(tab.locator('#more-pages')).to_be_hidden()
        toggle.press('Enter')
        expect(tab.locator('#more-pages').get_by_role('button')).to_have_count(6)
        toggle.press('Tab')
        expect(tab.get_by_role('button', name='Medicine Catalogue', exact=True)).to_be_focused()
        tab.keyboard.press('Escape')
        expect(toggle).to_be_focused()
        expect(tab.locator('#more-pages')).to_be_hidden()
        if width < 760:
            tab.locator('.mobile-close').click()
        return tab

    def navigate(tab, name):
        if tab.viewport_size['width'] < 600:
            tab.locator('.mobile-menu').click()
        sidebar=tab.locator('.sidebar')
        if name not in ('Overview','PharmaGuard','PharmaWatch') and tab.locator('#more-pages').is_hidden():
            sidebar.get_by_role('button',name='More pages',exact=True).click()
        item=sidebar.get_by_role('button',name=name,exact=True)
        item.click()
        expect(item).to_have_attribute('aria-current','page')
        if name in ('PharmaGuard','PharmaWatch'):
            tab.get_by_role('dialog').get_by_role('button',name='Got it').click()
            help_button = tab.locator('.topbar').get_by_role('button',name='How it works')
            expect(help_button).to_be_visible()
            assert help_button.evaluate('el => el.innerText.trim()==="" && el.getBoundingClientRect().right >= innerWidth-36')
            help_button.click()
            tab.get_by_role('dialog').get_by_role('button',name='Got it').click()
            if tab.locator('.toast-close').count(): tab.locator('.toast-close').click()
            assert tab.evaluate('document.body.scrollWidth <= innerWidth')
            expect(tab.locator('.filter-table').first).to_be_in_viewport()
        expect(tab.locator('input[type=password]')).to_have_count(0)

    page = enter(1440)
    navigate(page,'PharmaGuard')
    expect(page.get_by_text('1–50 of 65',exact=True)).to_be_visible()
    page.get_by_role('button',name='New synthetic observation',exact=True).click()
    page.get_by_label('I confirm this is an invented observation').check()
    page.get_by_role('button',name='Evaluate and save observation').click()
    expect(page.get_by_text('Synthetic observation saved and evaluated.')).to_be_visible()
    expect(page.get_by_text('1–50 of 66',exact=True)).to_be_visible()
    page.get_by_label('Outcome',exact=True).select_option('review_candidate')
    page.get_by_role('button',name='Filter observations').click()
    page.get_by_role('button',name='Inspect evidence').first.click()
    page.get_by_label('Review decision').select_option('assigned')
    page.get_by_label('Review note').fill('Synthetic QA reviewer assigned this example')
    page.get_by_label('I acknowledge this is a synthetic example only').check()
    page.get_by_role('button',name='Save synthetic review').click()
    expect(page.get_by_text('Synthetic review decision saved.')).to_be_visible()
    second = enter(390)
    navigate(second,'PharmaGuard')
    expect(second.get_by_text('1–50 of 65',exact=True)).to_be_visible()
    second.reload()
    expect(second.get_by_role('button',name='Try Full Demo')).to_be_visible()
    second.close()
    navigate(page,'PharmaWatch')
    page.get_by_role('button',name='Run a simulated scenario',exact=True).click()
    page.get_by_label('I confirm these are invented inventory inputs').check()
    page.get_by_role('button',name='Calculate and save scenario').click()
    expect(page.get_by_text('Synthetic scenario saved.')).to_be_visible()
    page.get_by_role('button',name='Trade',exact=True).click()
    page.get_by_role('button',name='Compare years').click()
    expect(page.get_by_text('Arithmetic comparison only',exact=True)).to_be_visible()
    page.get_by_role('button',name='Map',exact=True).click()
    expect(page.locator('[data-map-region]')).to_have_count(14)
    page.get_by_role('button',name='Inventory',exact=True).click()
    expect(page.get_by_text('1–49 of 49',exact=True)).to_be_visible()
    navigate(page,'Medicine Catalogue')
    page.get_by_role('button',name='View row 1',exact=True).click()
    expect(page.get_by_label('Review note')).to_be_visible()
    navigate(page,'Reconciliation')
    page.get_by_role('button',name='Inspect row 1',exact=True).click()
    expect(page.get_by_label('Review note')).to_be_visible()
    navigate(page,'Data & Sources')
    expect(page.get_by_role('heading',name='Source catalogue')).to_be_visible()
    navigate(page,'Import Center')
    expect(page.locator('input[type=file]')).to_have_count(0)
    page.get_by_role('button',name='Stage sample file').click()
    page.get_by_role('button',name='Confirm validation').click()
    expect(page.get_by_text('Batch action completed: validate')).to_be_visible()
    page.get_by_label('Reviewer note').fill('Synthetic trade for demonstration')
    page.get_by_label('I reviewed provenance').check()
    page.get_by_role('button',name='Approve for review').click()
    page.get_by_role('button',name='Promote aggregate trade').click()
    expect(page.get_by_text('Batch action completed: promote')).to_be_visible()
    navigate(page,'Reports')
    page.get_by_role('button',name='Generate report').click()
    with page.expect_download() as dl:
        page.get_by_role('button',name='Download JSON').click()
    report = json.loads(dl.value.path().read_text())
    assert report['data_class']=='synthetic' and 'DEMO ONLY' in report['payload']['limitations'][0]
    navigate(page,'Admin')
    expect(page.get_by_text('Session seconds')).to_be_visible()
    page.get_by_role('button',name='Exit demo').click()
    if public_demo:
        expect(page.get_by_role('button',name='Try Full Demo')).to_be_visible()
        expect(page.get_by_label('Role token')).to_have_count(0)
        navigate(page,'PharmaGuard')
        expect(page.get_by_text('1–50 of 65',exact=True)).to_be_visible()
        page.get_by_role('button',name='Exit demo').click()
    else:
        expect(page.get_by_label('Role token')).to_be_visible()
    assert not errors, errors
    browser.close()
    print('PASS: full demo, all pages, creation, review, sample import, download, isolation, refresh and exit.')
