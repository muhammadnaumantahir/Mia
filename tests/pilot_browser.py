"""Exercise Pilot's real link, find and scroll operations on an offline fixture."""
import os
from unittest.mock import patch
from playwright.sync_api import BrowserType, BrowserContext
from mia.sps.layers.execution.modules.execution_adapters.pilot import browser


if __name__=="__main__":
    launch=BrowserType.launch
    register=BrowserContext.route
    def headless(self,**kwargs):
        return launch(self,headless=True,executable_path=os.getenv("CHROME","/usr/bin/chromium"))
    def fixture(route):
        url=route.request.url
        if url=="https://example.org/":
            route.fulfill(content_type="text/html",body='<a href="/about">About</a><a href="https://elsewhere.example/">External</a>')
        elif url=="https://example.org/about":
            route.fulfill(content_type="text/html",body="<title>Example</title><p>Contact Mia</p>")
        else:
            route.abort()
    def offline(self,pattern,handler):
        def check(route):
            class Offline:
                request=route.request
                def continue_(self):
                    fixture(route)
                def abort(self):
                    route.abort()
            handler(Offline())
        return register(self,pattern,check)
    with patch.object(BrowserType,"launch",headless),patch.object(BrowserContext,"route",offline):
        assert "Contact Mia" in browser(["https://example.org","link About","find Contact","down"])
        try:
            browser(["https://example.org","link External"])
        except ValueError:
            pass
        else:
            raise AssertionError("External link accepted")
    print("Pilot checks passed")
