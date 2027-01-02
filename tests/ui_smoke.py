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
        if name=='Tasks':p.get_by_label('New reminder').fill('2020-01-01T11:00')
        click('Add')
        if name=='Tasks':
            click('Snooze 10 min')
            assert p.get_by_role('alert').count()==0
            p.get_by_label('Complete task').check()
        click('Remove')
    click('Mia Core')
    def desktop(route):
        endpoint=route.request.url.split("/")[-1]
        route.fulfill(json={"desktop":dict(enabled=True,apps=["Notepad"],keys=["Tab"],windows=[[1,2,"Demo"]]),"review":dict(review="one",summary="Open Notepad"),"cancel":dict(status="Cancelled"),"approve":dict(status="Action dispatched")}[endpoint])
    p.route("**/api/desktop*",desktop)
    p.route("**/api/desktop/*",desktop)
    click("Desktop")
    click("Review action")
    p.get_by_text("Open Notepad",exact=True).wait_for()
    click("Cancel")
    p.get_by_text("Cancelled",exact=True).wait_for()
    click("Review action")
    click("Approve")
    p.get_by_text("Action dispatched",exact=True).wait_for()
    click("Workspace")
    from PIL import Image
    import io
    data=io.BytesIO()
    Image.new('RGB',(200,120),'navy').save(data,format="PNG")
    p.route("**/api/vision",lambda r:r.fulfill(json={"answer":"Image reviewed"}))
    p.get_by_label("Choose image or PDF").set_input_files(dict(name="photo.png",mimeType="image/png",buffer=data.getvalue()))
    preview=p.get_by_alt_text("Analysis preview")
    preview.wait_for()
    preview.scroll_into_view_if_needed()
    rect=preview.bounding_box()
    p.mouse.move(rect['x']+5,rect['y']+5)
    p.mouse.down()
    p.mouse.move(rect['x']+95,rect['y']+70)
    p.mouse.up()
    p.wait_for_function("document.querySelector('img[alt=\"Analysis preview\"]').naturalWidth===90")
    p.get_by_label("Ollama vision model").fill("demo")
    click("Analyze locally")
    p.get_by_text("Image reviewed").wait_for()
    click("Clear preview")
    p.get_by_text("Live observation",exact=True).click()
    p.evaluate("""()=>{
      const camera=async()=>{
        const c=document.createElement('canvas')
        c.width=160;c.height=120
        const stream=c.captureStream(10)
        window.track=stream.getVideoTracks()[0]
        const id=setInterval(()=>{c.getContext('2d').fillRect(0,0,160,120);if(window.track.readyState==='ended')clearInterval(id)},50)
        return stream
      }
      navigator.mediaDevices.getDisplayMedia=camera
      window.originalCamera=navigator.mediaDevices.getUserMedia
      navigator.mediaDevices.getUserMedia=camera
    }""")
    p.route("**/api/gesture",lambda r:r.fulfill(json={"palm":True}))
    p.get_by_label("Open palm stops webcam and speech").check()
    click("Start webcam")
    p.get_by_text("Open palm detected · stopped").wait_for()
    assert p.evaluate("window.track.readyState==='ended'")
    p.get_by_label("Observation model").fill("fixture")
    click("Watch screen")
    p.get_by_text("Image reviewed").wait_for()
    click("Stop capture")
    assert p.evaluate("window.track.readyState==='ended'")
    p.evaluate("()=>{navigator.mediaDevices.getUserMedia=window.originalCamera}")
    click('Code graph')
    def knowledge(route):
        op=route.request.post_data_json["op"]
        route.fulfill(json={"list":[],"index":{"semantic":True},"search":{"mode":"Hybrid","hits":[dict(name="test.txt",page=1,chunk=1,text="Mia knowledge")]},"graph":[dict(topic="mia",sources=["test.txt"])]}[op])
    p.route("**/api/knowledge",knowledge)
    click("Knowledge")
    p.get_by_label("Index document").set_input_files(dict(name="test.txt",mimeType="text/plain",buffer=b"Mia knowledge"))
    p.get_by_text("Semantic index ready").wait_for()
    p.get_by_placeholder("Search documents").fill("Mia")
    click("Search")
    p.get_by_text("test.txt · p. 1 · passage 1").click()
    p.get_by_text("Mia knowledge",exact=True).wait_for()
    click("Knowledge graph")
    p.get_by_text("mia · 1").click()
    p.get_by_text("↳ test.txt").wait_for()
    click('Code graph')
    assert p.locator('details').count()==10
    for name in ['Evolution','Experiments','Text skills','Settings','Voice','Back to chat']: click(name)
    click('Mia Core'); click('Workspace'); click('Text skills')
    p.get_by_placeholder('Enter text').fill('Hello World')
    assert p.locator('output').inner_text()=='hello-world'
    def teach(first, second):
        for i,(source,target) in enumerate([("Example One",first),("Example Two",second)],1):
            p.get_by_label(f"Example {i}",exact=True).fill(source)
            p.get_by_label(f"Expected {i}",exact=True).fill(target)
        click("Find steps")
        click("Approve skill")
    p.get_by_text("Custom skills",exact=True).click()
    p.get_by_label("Skill name").fill("Headings")
    teach("EXAMPLE-ONE","EXAMPLE-TWO")
    assert p.get_by_label("Custom result").inner_text()=="HELLO-WORLD"
    assert "Example One" not in p.evaluate("localStorage.getItem('mia.compositions')")
    click("Workspace");click("Text skills")
    p.get_by_placeholder("Enter text").fill("Hello World")
    p.get_by_text("Custom skills",exact=True).click()
    p.get_by_label("Saved skill").select_option(label="Headings")
    p.get_by_text("Improve with examples",exact=True).click()
    teach("example one","example two")
    assert p.get_by_label("Custom result").inner_text()=="hello world"
    p.once("dialog",lambda d:d.accept())
    click("Undo revision")
    assert p.get_by_label("Custom result").inner_text()=="HELLO-WORLD"
    p.once("dialog",lambda d:d.accept())
    click("Delete skill")
    assert p.get_by_label("Custom result").count()==0
    p.get_by_label("Text operation").select_option("Uppercase")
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
    p.evaluate("""()=>{
      window.AudioContext=class {
        state='running';resume(){return Promise.resolve()} close(){return Promise.resolve()}
        createMediaStreamSource(){return {connect(){}}}
        createAnalyser(){return {fftSize:32,getFloatTimeDomainData(a){a.fill(window.loud?1:0);window.loud=false}}}
      }
      window.MediaRecorder=class {
        static isTypeSupported(){return true}
        start(){this.state='recording'}
        stop(){this.state='inactive';this.ondataavailable({data:new Blob(['clip'])})}
      }
      window.loud=true
      navigator.mediaDevices.getUserMedia=async()=>({getTracks:()=>[{stop(){window.released=true}}],getAudioTracks:()=>[{}]})
      speechSynthesis.speak=s=>s.onend()
    }""")
    calls=[]
    def clip(route):
        calls.append(route.request.url)
        route.fulfill(json=dict(action='ask',text='Voice request'))
    p.route('**/api/voice?*',clip)
    p.get_by_text('Hands-free conversation').click()
    click('Enable hands-free')
    p.get_by_text('Listening for a follow-up…').wait_for()
    p.evaluate('window.loud=true')
    p.get_by_text('Listening…',exact=True).wait_for()
    p.get_by_text('Listening for a follow-up…').wait_for()
    assert len(calls)==2 and 'follow=true' in calls[1]
    p.keyboard.press("Escape")
    assert p.evaluate("window.released")
    p.get_by_text("Hands-free conversation").click()
    p.get_by_label("Keep listening",exact=False).check()
    click("Enable hands-free")
    click("Notes")
    click("Stop background microphone")
    click('Settings')
    p.get_by_text('Brain & routing').click()
    p.get_by_label('Low memory').check()
    p.get_by_label('Coding model').fill('coder')
    p.route("**/api/models?*catalog=true",lambda r:r.fulfill(json=[
        {"owner":"a","id":"a/first"},{"owner":"b","id":"b/second"}]))
    for gateway in ("freellmapi","omniroute"):
        p.locator("select").first.select_option(gateway)
        click("Find models")
        p.get_by_label("Router provider").select_option("b")
        p.get_by_label("Search models").fill("second")
        click("b · b/second")
        assert p.get_by_label("Model ID").input_value()=="b/second"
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
        for page in ['Voice','Tasks','Notes','Settings','Mia Core','Desktop','Developer','Workspace','Capabilities','Code graph','Evolution','Experiments','Text skills','Workflows']:
            if w<760 and page in ['Voice','Tasks','Notes','Settings','Mia Core']:
                click("Sidebar")
            click(page)
            assert p.evaluate('document.body.scrollWidth<=innerWidth && document.querySelector("article").scrollWidth<=document.querySelector("article").clientWidth+1'),(w,page)
    print('passed')
