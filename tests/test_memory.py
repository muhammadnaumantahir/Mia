from unittest import TestCase
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path
from fastapi.testclient import TestClient
from mia.app import app,recall

class Memory(TestCase):
    def test_memory(self):
        with TemporaryDirectory() as folder, patch.object(Path,"home",return_value=Path(folder)):
            client=TestClient(app)
            def change(op):
                return client.post("/api/memory",json={"operation":op,"text":"Preferred language Urdu"},headers={"x-mia-memory":"1"}).json()
            self.assertEqual(change("save"),["Preferred language Urdu"])
            self.assertEqual(change("save"),recall("preferred language"))
            self.assertFalse(recall("unknown"))
            self.assertFalse(change("forget"))
            self.assertFalse(change("list"))
