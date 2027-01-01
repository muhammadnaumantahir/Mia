import os
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
    p=browser.new_page()
    p.set_default_timeout(3500)
    p.on('pageerror',lambda error:print(error))
    p.route('**/api/chat',lambda route:route.fulfill(json={'content':'Hello there'}))
    p.goto('http://127.0.0.1:5201')
    def click(name): p.get_by_role('button',name=name,exact=True).first.click()
    p.locator('textarea').fill('hey')
    click('Skip')
    click('Send')
    p.get_by_text('Hello there',exact=False).first.wait_for()
    for name in ['Tasks','Notes']:
        click(name)
        p.get_by_label(name,exact=True).fill('test')
        click('Add')
        click('Remove')
    click('Mia Core')
    click('Code graph')
    assert p.locator('details').count()==10
    for name in ['Evolution','Experiments','Text skills','Settings','Voice','Back to chat']: click(name)
    click('Mia Core'); click('Workspace'); click('Text skills')
    p.get_by_placeholder('Enter text').fill('Hello World')
    assert p.locator('output').inner_text()=='hello-world'
    for w in [1280,960,390]:
        p.set_viewport_size(dict(width=w,height=720))
        p.reload()
        p.locator('textarea').wait_for()
        assert p.evaluate('document.body.scrollWidth<=innerWidth')
    print('passed')
