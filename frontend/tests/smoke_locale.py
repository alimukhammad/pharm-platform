"""Language navigation and administrator operations panel test."""
import os
from playwright.sync_api import sync_playwright,expect
URL=os.getenv('SMOKE_UI_URL','http://127.0.0.1:5173')
with sync_playwright() as p:
    options={'headless':True,'args':['--no-sandbox']}
    if os.getenv('CHROMIUM_EXECUTABLE'):options['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
    browser=p.chromium.launch(**options);page=browser.new_page(viewport={'width':1440,'height':1000})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(URL)
    language=page.get_by_label('Language / Til / Язык')
    language.select_option('uz')
    expect(page.locator('html')).to_have_attribute('lang','uz')
    page.locator('.mobile-menu').click()
    page.get_by_role('button',name='Boshqa sahifalar',exact=True).click()
    page.get_by_role('button',name='Import markazi',exact=True).click()
    expect(page.get_by_role('heading',name='Import markazi')).to_be_visible()
    expect(page.get_by_label('Rol tokeni')).to_be_visible()
    language.select_option('ru')
    expect(page.get_by_role('heading',name='Центр импорта')).to_be_visible()
    page.locator('.mobile-menu').click()
    expect(page.get_by_role('button',name='Ещё страницы',exact=True)).to_have_attribute('aria-expanded','true')
    page.get_by_role('button',name='Администрирование',exact=True).click()
    expect(page.get_by_role('heading',name='Операционный статус')).to_be_visible()
    page.get_by_label('Токен роли').fill(os.environ['INGEST_ADMIN_TOKEN'])
    page.get_by_role('button',name='Загрузить операционный статус').click()
    expect(page.get_by_text('Автоматическая загрузка отключена',exact=False).first).to_be_visible()
    page.reload()
    expect(page.locator('html')).to_have_attribute('lang','ru')
    page.get_by_label('Language / Til / Язык').select_option('en')
    expect(page.get_by_role('heading',name='Executive overview')).to_be_visible()
    assert not errors,errors
    browser.close()
    print('PASS: Uzbek/Russian navigation, translated role labels, protected operations, locale persistence, English fallback.')
