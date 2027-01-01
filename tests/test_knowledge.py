from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from mia.app import app
from mia.sps.layers.knowledge.modules.project_knowledge import library
from base64 import b64encode

class Knowledge(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home=patch.object(Path,"home",return_value=Path(tmp.name))
        home.start()
        self.addCleanup(home.stop)
        self.api=TestClient(app)

    def call(self,op,data="",name=""):
        return self.api.post("/api/knowledge",json=dict(op=op,data=data,name=name),
            headers={"x-mia-memory":"1"})

    @patch("mia.application.knowledge.chat",return_value='["Likes tea","Likes tea","password: secret"]')
    def test_extraction(self,model):
        self.assertEqual(self.call("extract","I like tea").json(),["Likes tea"])
        self.assertEqual(self.call("extract","my password is private").json(),[])
        self.assertEqual(model.call_count,1)
        self.assertEqual(self.call("graph").json(),[])

    @patch.object(library,"embed",side_effect=OSError)
    def test_index(self,_):
        for name in ("one.md","two.txt"):
            self.assertFalse(self.call("index",b64encode(b"Python projects").decode(),name).json()["semantic"])
        self.assertEqual(len(self.call("search","python").json()["hits"]),2)
        self.assertEqual(len(self.call("graph").json()[0]["sources"]),2)
        self.assertEqual(self.call("index","bad","one.md").status_code,422)
        self.assertEqual(len(self.call("list").json()),2)
        self.assertEqual(len(self.call("remove",name="one.md").json()),1)
        self.assertEqual(len(self.call("graph").json()[0]["sources"]),1)

    @patch.object(library.OllamaEmbedder,"_embed_batch",return_value=[[3,4]])
    def test_semantic(self,_):
        self.call("index",b64encode(b"car").decode(),"vehicle.csv")
        result=self.call("search","automobile").json()
        self.assertEqual(result["mode"],"Hybrid")
        self.assertEqual(result["hits"][0]["text"],"car")

    def test_source(self):
        nodes={m["module"]:m for m in self.api.get("/api/source-map").json()}
        self.assertIn("mia.brain",nodes["mia.app"]["imports"])
        self.assertIn("mia.app",nodes["mia.brain"]["usedBy"])
        self.assertIn("prepare",nodes["mia.brain"]["symbols"])
