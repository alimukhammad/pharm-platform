"""Demonstration notices stay out of the layout and expire once per page entry."""
import os
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    options={'headless':True}
    if os.getenv('CHROMIUM_EXECUTABLE'):
        options['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
    browser=pw.chromium.launch(**options)
    for width in (1440,390):
        page=browser.new_page(viewport={'width':width,'height':850},reduced_motion='reduce')
        page.set_default_timeout(5000)
        page.clock.install(time=1700000000)
        page.clock.pause_at(1700000001)
        page.goto(os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173'))
        toast=page.locator('.demo-toast')
        def navigate(name):
            if width<500: page.locator('.mobile-menu').click()
            if name=='Import Center': page.get_by_role('button',name='More pages',exact=True).click()
            page.locator('.sidebar').get_by_role('button',name=name,exact=True).click()
        expect(toast).to_have_count(1)
        expect(toast).to_contain_text('All displayed preview values are invented.')
        expect(page.locator('.demo-banner,.intel-mode')).to_have_count(0)
        assert toast.evaluate("""el=>{
            const rect=el.getBoundingClientRect();
            const bar=document.querySelector('.topbar').getBoundingClientRect();
            const actions=document.querySelector('.top-actions').getBoundingClientRect();
            const placed=innerWidth<=760 ? rect.top>=bar.bottom && rect.top<=72 && innerWidth-rect.right<=20
                : rect.top>=bar.top && rect.bottom<=bar.bottom && rect.right<=actions.left;
            return placed && rect.right<=innerWidth && el.scrollWidth<=el.clientWidth
        }""")
        hero=page.locator('.intel-hero')
        top=hero.bounding_box()['y']
        page.clock.fast_forward(14999)
        expect(toast).to_be_visible()
        page.clock.fast_forward(1)
        expect(toast).to_have_count(0)
        assert hero.bounding_box()['y']==top
        navigate('PharmaGuard')
        expect(toast).to_contain_text('Prices are simulated.')
        page.clock.fast_forward(9000)
        navigate('PharmaWatch')
        expect(toast).to_contain_text('Stock scenarios are simulated.')
        page.clock.fast_forward(6000)
        expect(toast).to_be_visible()
        toast.get_by_role('button',name='Close').click()
        expect(toast).to_have_count(0)
        navigate('Import Center')
        toast.get_by_role('button',name='Source status').click()
        expect(page.get_by_role('heading',name='Data & Sources',exact=True)).to_be_visible()
        expect(toast).to_have_count(1)
        page.close()
    browser.close()
    print('PASS: desktop and mobile toast placement, 15-second timeout, stable layout, navigation and dismissal.')
