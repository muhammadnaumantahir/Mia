"""Bounded, reviewed desktop and browser runs."""

from urllib.parse import urlsplit, urljoin


def adjust(op, level):
    if op=="brightness":
        import screen_brightness_control as screen
        screen.set_brightness(level)
    else:
        import pythoncom
        pythoncom.CoInitialize()
        try:
            from pycaw.pycaw import AudioUtilities
            endpoint=AudioUtilities.GetSpeakers().EndpointVolume
            endpoint.SetMasterVolumeLevelScalar(level/100,None)
        finally:
            pythoncom.CoUninitialize()


def metrics():
    import psutil
    from pathlib import Path
    power=psutil.sensors_battery()
    return {"CPU":psutil.cpu_percent(interval=.15),"RAM":psutil.virtual_memory().percent,
            "Disk":psutil.disk_usage(str(Path.home())).percent,
            **({"Battery":power.percent} if power else {})}


def browser(script):
    from playwright.sync_api import sync_playwright
    url,*steps=script
    origin=urlsplit(url).netloc
    def allowed(value):
        parsed=urlsplit(value)
        return parsed.scheme=="https" and parsed.netloc==origin
    with sync_playwright() as pw:
        instance=pw.chromium.launch(headless=False)
        try:
            page=instance.new_page(accept_downloads=False,service_workers="block")
            page.set_default_timeout(7000)
            def guard(route):
                req=route.request
                if req.method=="GET" and allowed(req.url):
                    route.continue_()
                else:
                    route.abort()
            page.context.route("**/*",guard)
            page.goto(url,wait_until="domcontentloaded")
            for step in steps:
                if not allowed(page.url):
                    raise ValueError()
                if step.startswith("link "):
                    href=page.get_by_role("link",name=step[5:],exact=True).get_attribute("href")
                    if not href or not allowed(urljoin(page.url,href)):
                        raise ValueError()
                    page.goto(urljoin(page.url,href),wait_until="domcontentloaded")
                elif step.startswith("find "):
                    page.get_by_text(step[5:],exact=False).first.scroll_into_view_if_needed()
                else:
                    page.mouse.wheel(0,600 if step=="down" else -600)
                    page.wait_for_timeout(250)
            if not allowed(page.url):
                raise ValueError()
            return page.title()+" · "+page.locator("body").inner_text()[:1800]
        finally:
            instance.close()


def propose(action, model, goal):
    from mia.integrations.ai.providers.ollama.client import chat
    from mia.brain import TAG
    import re
    if not re.fullmatch(TAG,model) or "cloud" in model.lower():
        raise ValueError()
    syntax = ("Start with the exact HTTPS URL in the request. Then use link LABEL, find TEXT, up or down."
              if action=="browser pilot" else
              "For the selected window use focus, move X Y, click X Y, key Tab, key Down, key Up or type TEXT (Notepad only). Never guess coordinates.")
    return chat(model,[{"role":"system","content":"Return only a pipe-separated script of 1-8 steps. "+syntax+
                        " No markdown. Return INVALID if unsupported."},
                       {"role":"user","content":goal}]).strip()
