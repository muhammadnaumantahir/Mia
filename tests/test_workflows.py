from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from mia.app import app


class Workflows(TestCase):
    def setUp(self):
        self.client = TestClient(app,headers={"X-Mia-Studio":"1"})

    def run_steps(self,text,*steps):
        return self.client.post("/api/workflows/run",json={"text":text,"steps":[
            {"op":s} if isinstance(s,str) else {"op":s[0],"arg":s[1]} for s in steps]})

    def test_data(self):
        result = self.run_steps('[{"price":0.1},{"price":0.2}]',("field","price"),"sum")
        self.assertEqual(result.json()["output"],"0.3")
        result = self.run_steps("one two three four",("chunks","2"),("prefix","Read "))
        self.assertEqual(result.json()["output"],"Read one two\nRead three four")

    def test_bounds(self):
        for op in ("shell",("chunks","0"),"sum",("field","x")):
            self.assertEqual(self.run_steps("invalid",op).status_code,422)
        self.assertEqual(self.run_steps("a\n"*501,"lines").status_code,422)
        self.assertEqual(self.run_steps("x",*(["trim"]*17)).status_code,422)
        self.assertEqual(self.run_steps("1e9999999","sum").status_code,422)

    @patch("mia.sps.runtime.workflows.chat",side_effect=['{"steps":[{"op":"shell"}]}','{"steps":[{"op":"lower"}]}'])
    def test_repair(self,chat):
        result = self.client.post("/api/workflows/create",json={"model":"test","goal":"lowercase"})
        self.assertEqual(result.json()["steps"][0]["op"],"lower")
        self.assertEqual(chat.call_count,2)
