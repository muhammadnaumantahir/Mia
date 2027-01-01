import os
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from mia.app import app
from mia.application.studio import test_command as command

class Studio(TestCase):
    def call(self,op,source="x = 1\n",change=""):
        return TestClient(app).post("/api/studio",headers={"x-mia-studio":"1"},json=dict(op=op,source=source,change=change))

    def test_inspect(self):
        data=self.call("inspect","raise Exception()\ndef test_item(x=[]): pass").json()
        self.assertIn("1 test candidates",data["report"])
        self.assertIn("Mutable default",data["report"])
        self.assertFalse(self.call("inspect","def bad(").json()["valid"])

    def test_patch(self):
        data=self.call("patch",change="--- a/example.py\n+++ b/example.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n").json()
        self.assertEqual(data["candidate"],"x = 2\n")
        self.assertIn("-x = 1",data["diff"])
        self.assertFalse(self.call("edit",change="if:").json()["valid"])

    def test_reject(self):
        for data in ("@@ -1 +1 @@\n-stale\n+new","@@ -23,0 +24 @@\n+x","+++ b/wrong.py\n@@ -1 +1 @@\n-x = 1\n+x = 3","@@ -1,2 +1 @@\n-x = 1\n+x = 2"):
            self.assertEqual(self.call("patch",change=data).status_code,422)

    def test_container(self):
        with patch.dict(os.environ,MIA_DOCKER_TESTS="0"):
            self.assertEqual(self.call("test").status_code,503)
        for flag in ("--network=none","--read-only","--cap-drop=ALL","--pull=never"):
            self.assertIn(flag,command("testing"))

    def test_github(self):
        self.assertEqual(self.call("github","org/project","Issues").json()["url"],"https://github.com/org/project/issues")
        self.assertEqual(self.call("github","org/..","Code").status_code,422)
