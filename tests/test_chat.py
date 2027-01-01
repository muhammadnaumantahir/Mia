import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from mia.app import app
from mia.model_gateway import BASE,LOCAL,recent

class GatewayTests(unittest.TestCase):
    def setUp(self):
        recent.clear()
        self.api=TestClient(app)
        self.calls=[]
        self.responses=[]
        def handle(request):
            self.calls.append(request)
            return self.responses.pop(0)
        replace=patch("mia.model_gateway.client",lambda:httpx.AsyncClient(transport=httpx.MockTransport(handle)))
        replace.start()
        self.addCleanup(replace.stop)

    def send(self,text="hello",**options):
        return self.api.post("/api/chat",json=dict(model="primary",messages=[dict(role="user",content=text)],**options))

    def test_identity(self):
        self.assertIn("Mia",self.send("Who are you?").json()["content"])
        self.assertFalse(self.calls)

    def test_local(self):
        self.responses=[httpx.Response(200,json={"message":{"content":"yes"}})]
        self.assertEqual(self.send("اردو",urdu="urdu",compact=True).json()["content"],"yes")
        request=json.loads(self.calls[0].content)
        self.assertEqual(request["model"],"urdu")
        self.assertEqual(request["keep_alive"],0)
        self.assertEqual(request["messages"][0]["role"],"system")
        self.assertNotIn("اردو",self.api.get("/api/routes").text)

    def test_fallback(self):
        self.responses=[httpx.Response(404),httpx.Response(503),httpx.Response(200,json={"message":{"content":"ok"}})]
        self.assertTrue(self.send("debug code",coding="coder",backup="backup").json()["route"]["fallback"])
        self.assertEqual([json.loads(r.content)["model"] for r in self.calls],["coder","primary","backup"])
        self.assertTrue(all(r.url.host=="127.0.0.1" for r in self.calls))

    def test_consent(self):
        self.assertEqual(self.send(provider="openai",approved="groq:primary").status_code,403)
        self.assertEqual(self.send(provider="https://invalid").status_code,400)
        self.assertEqual(self.send("code",coding="test:cloud").status_code,400)
        self.assertFalse(self.calls)

    def test_no_redirect(self):
        self.responses=[httpx.Response(302,headers={"location":"https://example.org"})]
        self.assertEqual(self.send(backup="backup").status_code,502)
        self.assertEqual(len(self.calls),1)

    def test_providers(self):
        for provider in BASE.keys()-{"ollama"}:
            with self.subTest(provider=provider),patch.dict(os.environ,{"MIA_"+provider.upper()+"_KEY":"test-key"}):
                data={"choices":[{"message":{"content":"yes"}}]}
                if provider=="anthropic":
                    data={"content":[{"type":"text","text":"yes"}]}
                self.responses=[httpx.Response(200,json=data)]
                result=self.send(provider=provider,approved=provider+":primary")
                self.assertEqual(result.json()["content"],"yes")
                self.assertTrue(str(self.calls[-1].url).startswith(BASE[provider]))
                self.assertNotIn("test-key",self.api.get("/api/routes").text)

    def test_models(self):
        self.responses=[httpx.Response(200,json={"models":[{"name":"local"}]}),httpx.Response(503)]
        self.assertEqual(self.api.get("/api/models").json(),["local"])
        self.assertEqual(self.api.get("/api/models").status_code,503)

    def test_invalid(self):
        self.assertEqual(self.send("a"*6001,compact=True).status_code,422)
        self.responses=[httpx.Response(200,json={})]
        self.assertEqual(self.send().status_code,502)

class Loopback(unittest.TestCase):
    def test_real_http(self):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        from threading import Thread
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.server.request_body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"message":{"content":"local response"}}')
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            server.timeout=3
            worker=Thread(target=server.handle_request,daemon=True)
            worker.start()
            with patch.dict(BASE,ollama=f"http://127.0.0.1:{server.server_port}/api"):
                result=TestClient(app).post("/api/chat",json={"model":"demo","messages":[{"role":"user","content":"Hi"}]})
                self.assertEqual(result.json()["content"],"local response")
                self.assertEqual(server.request_body["model"],"demo")
            worker.join(4)
