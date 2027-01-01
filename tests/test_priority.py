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
        failed=self.call("generate").json()
        self.assertEqual(failed["kind"],"failed")
        self.assertFalse(self.call("status").json()["enabled"])
        self.model.return_value=SOURCE
        data=self.call("generate",head=failed["head"]).json()
        self.assertEqual(self.call("reject",head=data["head"],digest=data["digest"]).json()["kind"],"rejected")
        self.assertFalse(self.call("status").json()["enabled"])

    def test_repair_improve_and_restore(self):
        original=SOURCE.replace("if done","if done == True")
        self.model.side_effect=["def priority(due, done, now): return 'due'",original,SOURCE]
        proposal=self.call("generate").json()
        self.assertEqual(proposal["kind"],"proposed")
        self.assertIn("future",self.model.call_args_list[1].args[1][0]["content"])
        active=self.call("approve",head=proposal["head"],digest=proposal["digest"]).json()
        change=self.call("improve",head=active["head"]).json()
        self.assertTrue(change["checks"]["smaller expression"])
        self.assertEqual(self.call("status").json()["current"],original.strip())
        self.assertEqual(self.call("classify",rows=[dict(done=True)]).json()["labels"],["completed"])
        newer=self.call("approve",head=change["head"],digest=change["digest"]).json()
        self.assertEqual(self.call("status").json()["current"],SOURCE.strip())
        self.assertEqual(self.call("rollback",head=active["head"]).status_code,409)
        self.assertEqual(self.call("rollback",head=newer["head"]).json()["source"],original.strip())

    def test_no_gain_and_concurrent_disable(self):
        proposal=self.call("generate").json()
        self.call("approve",head=1,digest=proposal["digest"])
        failure=self.call("improve",head=2).json()
        self.assertEqual(failure["kind"],"failed")
        self.assertTrue(self.call("status").json()["enabled"])
        def disable(*args):
            self.assertEqual(self.call("disable",head=failure["head"]).status_code,200)
            return SOURCE
        self.model.side_effect=disable
        self.assertEqual(self.call("improve",head=failure["head"]).status_code,409)
        self.assertFalse(self.call("status").json()["enabled"])
