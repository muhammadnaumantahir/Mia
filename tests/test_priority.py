from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from mia.app import app

SOURCE="""def priority(due, done, now):
    return 'completed' if done else 'undated' if not due else 'due' if due <= now else 'scheduled'
"""

class PriorityTests(TestCase):
    def setUp(self):
        home=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(Path,"home",return_value=Path(home)))
        self.model=self.enterContext(patch("mia.sps.runtime.priority.chat",return_value=SOURCE))

    def call(self,op,**data):
        return TestClient(app).post("/api/priority",headers={"x-mia-studio":"1"},json=dict(op=op,**data))

    def test_lifecycle(self):
        self.assertEqual(self.call("classify").status_code,409)
        p=self.call("generate").json()
        self.assertEqual(p["kind"],"proposed")
        self.assertTrue(all(p["checks"].values()))
        self.assertEqual(self.call("status").json()["pending"]["source"],SOURCE.strip())
        self.assertEqual(self.call("approve",head=1,digest="changed").status_code,409)
        active=self.call("approve",head=1,digest=p["digest"]).json()
        self.assertEqual(active["kind"],"active")
        self.assertEqual(self.call("approve",head=1,digest=p["digest"]).status_code,409)
        result=self.call("classify",rows=[dict(done=True),dict(done=False),dict(done=False,due="2000-01-01T01:01")])
        self.assertEqual(result.json()["labels"],["completed","undated","due"])
        self.model.assert_called_once()
        self.assertEqual(self.call("disable",head=2).json()["kind"],"disabled")
        self.assertEqual(self.call("classify").status_code,409)

    def test_denied(self):
        self.model.return_value="def priority(due, done, now): return print(due)"
        self.assertEqual(self.call("generate").json()["kind"],"failed")
        self.assertFalse(self.call("status").json()["enabled"])
        self.model.return_value=SOURCE
        data=self.call("generate",head=1).json()
        self.assertEqual(self.call("reject",head=2,digest=data["digest"]).json()["kind"],"rejected")
        self.assertFalse(self.call("status").json()["enabled"])
