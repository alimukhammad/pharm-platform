"""Open a workspace page through the shared desktop and mobile menu."""
from playwright.sync_api import expect


def navigate_to(page, name):
    page.get_by_role('button', name='Menu', exact=True).click()
    menu = page.locator('#site-menu')
    if name not in ('Overview', 'PharmaGuard', 'PharmaWatch') and menu.locator('#more-pages').is_hidden():
        menu.get_by_role('button', name='More pages', exact=True).click()
    menu.get_by_role('button', name=name, exact=True).click()
    expect(menu).to_be_hidden()
