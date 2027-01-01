import io,base64
from unittest import TestCase
from unittest.mock import patch
from pypdf import PdfWriter
from fastapi.testclient import TestClient
from mia.app import app

class Vision(TestCase):
    @patch("mia.sps.layers.knowledge.modules.snapshot_management.vision.local.httpx.post")
    def test_page(self,post):
        pdf=PdfWriter()
        pdf.add_blank_page(300,400)
        buf=io.BytesIO()
        pdf.write(buf)
        client=TestClient(app)
        payload=dict(data=base64.b64encode(buf.getvalue()).decode(),page=1)
        result=client.post("/api/page",json=payload).json()
        self.assertEqual(result["pages"],1)
        payload["page"]=2
        self.assertEqual(client.post("/api/page",json=payload).status_code,422)
        req=dict(image=result["image"],question="Describe",model="test-cloud")
        self.assertEqual(client.post("/api/vision",json=req).status_code,400)
        post.assert_not_called()
        req["model"]="local"
        post.return_value.json.return_value={"message":{"content":"Blank"}}
        self.assertEqual(client.post("/api/vision",json=req).json()["answer"],"Blank")
        self.assertTrue(post.call_args.args[0].startswith("http://127.0.0.1:11434/"))
