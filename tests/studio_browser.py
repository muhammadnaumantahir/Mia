"""Run from repository root after npm run build, with PYTHONPATH=src."""
import os
import socket
import threading
import time
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright
import uvicorn
from mia.app import app

if __name__=="__main__":
    app.mount("/",StaticFiles(directory="frontend/dist",html=True))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        server=uvicorn.Server(uvicorn.Config(app,log_level="error"))
        threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True).start()
        for _ in range(100):
            if server.started: break
            time.sleep(.05)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROME","/usr/bin/chromium"),args=["--no-sandbox"])
            page=browser.new_page()
            page.set_default_timeout(4000)
            page.goto("http://127.0.0.1:"+str(sock.getsockname()[1]))
            def click(name):
                page.get_by_role("button",name=name,exact=True).first.click()
            click("Skip")
            click("Mia Core")
            click("Developer")
            page.get_by_label("Import Python copy").set_input_files(dict(name="demo.py",mimeType="text/plain",buffer=b"x = 1\n"))
            click("Inspect source")
            page.get_by_text("Syntax OK.",exact=False).wait_for()
            page.get_by_text("Unified patch").click()
            page.get_by_label("Unified diff").fill("@@ -1 +1 @@\n-x = 1\n+x = 2\n")
            click("Review patch")
            page.on("dialog",lambda dialog:dialog.accept())
            click("Apply reviewed changes")
            editor=page.get_by_label("Python source")
            assert editor.input_value()=="x = 2\n"
            click("Undo update")
            assert editor.input_value()=="x = 1\n"
            page.add_init_script("""(()=>{window.fileText='x = 1\\n'; window.showOpenFilePicker=async()=>[{
             getFile:async()=>new File([window.fileText],'demo.py'),
             createWritable:async()=>({write:async s=>window.fileText=s,close:async()=>{},abort:async()=>{}})
            }]})()""")
            page.reload()
            click("Mia Core")
            click("Developer")
            click("Open for editing")
            page.get_by_text("demo.py · File editing").wait_for()
            editor.fill("x = 3\n")
            click("Review edit")
            page.evaluate("window.fileText='changed'")
            click("Apply reviewed changes")
            page.get_by_text("File changed. Reopen and review.").wait_for()
            assert page.evaluate("window.fileText")=="changed"
            from test_priority import SOURCE
            from tempfile import TemporaryDirectory
            from pathlib import Path
            from unittest.mock import patch
            with TemporaryDirectory() as tmp, patch.object(Path,"home",return_value=Path(tmp)), patch("mia.sps.runtime.priority.chat",side_effect=["bad",SOURCE.replace("if done","if done == True"),SOURCE]):
                click("Evolution")
                page.get_by_label("Ollama coding model").fill("fixture")
                click("Generate candidate")
                click("Activate reviewed code")
                page.get_by_text("Disable priority").wait_for()
                click("Try simpler code")
                click("Activate reviewed code")
                click("Restore revision 3")
                page.get_by_text("Restore revision 5").wait_for()
                click("Tasks")
                page.get_by_placeholder("Add a task").fill("Review")
                click("Add")
                click("Check priority")
                page.get_by_text("undated",exact=True).wait_for()
            click("Notes")
            page.get_by_label("Notes",exact=True).fill("Review\nWrite report\nWrite report")
            click("Add")
            page.get_by_text("Use text",exact=True).first.click()
            assert page.get_by_label("Transfer preview").inner_text()=="Write report"
            click("Create tasks")
            click("Tasks")
            assert page.get_by_label("Complete task").count()==2
            page.get_by_text("Edit or share").first.click()
            page.get_by_text("Use text",exact=True).first.click()
            click("Save note")
            page.get_by_label("Destination").select_option("Draft")
            click("Add to draft")
            assert page.locator("textarea").input_value()=="Write report"
            click("Notes")
            page.get_by_text("Write report",exact=True).wait_for()
            click("Mia Core")
            click("Workflows")
            page.get_by_label("Workflow name").fill("Checklist")
            page.get_by_role("combobox",name="Start").select_option("Notes")
            page.get_by_label("Test input").fill("One\nTwo")
            click("Run preview")
            click("Approve and enable")
            page.reload()
            click("Notes")
            page.get_by_label("Notes",exact=True).fill("Pack\nPack\nTravel")
            click("Add")
            page.wait_for_function("JSON.parse(localStorage['mia.Tasks']).length===4")
            click("Tasks")
            page.get_by_text("Pack",exact=True).wait_for()
            click("Mia Core")
            click("Workflows")
            click("Pause")
            click("Notes")
            page.get_by_label("Notes",exact=True).fill("Paused entry")
            with page.expect_response("**/api/workflows/run") as response:
                click("Add")
                click("Mia Core")
                click("Workflows")
                click("Load")
                page.get_by_label("Test input").fill("Manual")
                click("Run preview")
            assert response.value.request.post_data_json["text"]=="Manual"
            assert page.evaluate("JSON.parse(localStorage['mia.Tasks']).length")==4
            print("Studio browser checks passed")
            browser.close()
        server.should_exit=True
