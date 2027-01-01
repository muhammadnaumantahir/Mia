import json
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def chat(model, messages):
    request = Request("http://127.0.0.1:11434/api/chat",
                      json.dumps(dict(model=model, messages=messages, stream=False)).encode(),
                      {"Content-Type":"application/json"})
    with build_opener(ProxyHandler({}), LocalOnly()).open(request, timeout=90) as response:
        return json.load(response)["message"]["content"]
