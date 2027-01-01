import os
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
    p=browser.new_page()
    p.set_default_timeout(3500)
    p.on('pageerror',lambda error:print(error))
    p.route('**/api/chat',lambda route:route.fulfill(content_type="application/x-ndjson",body='{"delta":"Hello "}\n{"delta":"there"}\n{"route":{"provider":"ollama","model":"test","ms":2}}\n'))
    p.goto('http://127.0.0.1:5201')
    def click(name): p.get_by_role('button',name=name,exact=True).first.click()
    p.locator('textarea').fill('hey')
    click('Skip')
    click('Send')
    p.get_by_text('Hello there',exact=False).first.wait_for()
    p.evaluate("""() => {
      window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}}
      Object.defineProperty(window,'speechSynthesis',{value:{
        getVoices:()=>[{voiceURI:'test',localService:true,lang:'en-US'}],
        speak:s=>window.spoken=s.text,pause:()=>{},resume:()=>{},cancel:()=>{},
        addEventListener:()=>{},removeEventListener:()=>{}
      }})
    }""")
    click("Read aloud")
    assert p.evaluate("window.spoken")=="Hello there"
    click("Pause"); click("Resume"); click("Stop")
    click("Read aloud"); p.keyboard.press("Escape")
    p.get_by_text("Read aloud").wait_for()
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
    p.locator("select").select_option("Uppercase")
    click("Review default"); click("Approve"); click("Evolution")
    p.once("dialog",lambda d:d.accept())
    click("Restore")
    click("Experiments");click("Run checks")
    assert p.get_by_text("Passed", exact=False).count()==4
    click("Workspace")
    p.get_by_label("Choose file").set_input_files(dict(name="demo.txt",mimeType="text/plain",buffer=b"demo"))
    click("Add to chat")
    assert p.locator("textarea").input_value()=="demo"
    p.route("**/api/models*",lambda r:r.fulfill(json=["local-test"]))
    click("Settings");click("Find models");click("local-test")
    assert p.get_by_label("Local Ollama model").input_value()=="local-test"
    click("Voice & audio");click("Test microphone")
    p.get_by_text("Microphone unavailable",exact=False).wait_for()
    click('Settings')
    p.get_by_text('Brain & routing').click()
    p.get_by_label('Low memory').check()
    p.get_by_label('Coding model').fill('coder')
    p.locator('select').first.select_option('groq')
    p.get_by_label('Model ID').fill('demo')
    click('Back to chat')
    p.once('dialog',lambda dialog:dialog.dismiss())
    click('Send')
    assert p.locator('textarea').input_value()=='demo'
    for w in [1280,960,390]:
        p.set_viewport_size(dict(width=w,height=720))
        p.reload()
        p.locator('textarea').wait_for()
        for page in ['Voice','Tasks','Notes','Settings','Mia Core','Workspace','Capabilities','Code graph','Evolution','Experiments','Text skills']:
            if w<760 and page in ['Voice','Tasks','Notes','Settings','Mia Core']:
                click("Sidebar")
            click(page)
            assert p.evaluate('document.body.scrollWidth<=innerWidth && document.querySelector("article").scrollWidth<=document.querySelector("article").clientWidth+1'),(w,page)
    print('passed')
