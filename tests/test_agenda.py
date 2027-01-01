from unittest import TestCase
from fastapi.testclient import TestClient
from mia.app import app

class Agenda(TestCase):
    def test_export(self):
        api=TestClient(app)
        data=dict(kind="calendar",due="2027-02-03T23:45",title="Demo, Mia")
        event=api.post("/api/handoff",json=data).json()["ics"]
        self.assertIn("DTEND:20270204T001500",event)
        self.assertIn(r"Demo\, Mia",event)
        data.update(kind="mail",address="test@example.org")
        self.assertIn("mailto:test@example.org?",api.post("/api/handoff",json=data).json()["link"])
        data["address"]+="\nbcc:other@example.org"
        self.assertEqual(api.post("/api/handoff",json=data).status_code,422)
