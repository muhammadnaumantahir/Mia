import unittest
from unittest.mock import patch,Mock
from fastapi.testclient import TestClient
from mia.app import app
from mia.sps.layers.execution.modules.execution_adapters.voice.wake_session import engine
from mia.integrations.speech.local_desktop.whisper import FasterWhisperBackend

class Voice(unittest.TestCase):
    def test_voice(self):
        api=TestClient(app)
        self.assertEqual(api.post("/api/voice",content=b"x").status_code,400)
        with patch.object(engine,"transcribe") as fn:
            for text,follow,action in [("hey miami",False,"idle"),("Hey Mia!",False,"listen"),("Hey Mia, hello",False,"ask"),("hello",True,"ask"),("stop listening",True,"stop"),("ہیلو میا، کیا حال ہے",False,"ask")]:
                fn.return_value.text=text
                result=api.post("/api/voice",params=dict(language="ur",follow=follow),content=b"\x1aE\xdf\xa3").json()
                self.assertEqual(result["action"],action)
                self.assertEqual(fn.call_args.kwargs["language"],"ur")

    def test_cpu_retry(self):
        rec=FasterWhisperBackend()
        rec._model=Mock()
        rec._model.transcribe.side_effect=RuntimeError("CUDA failure")
        cpu=Mock()
        cpu.transcribe.return_value=([Mock(text="hello",start=0,end=1)],Mock())
        with patch("mia.integrations.speech.local_desktop.whisper.WhisperModel",return_value=cpu):
            self.assertEqual(rec.transcribe(b"x").text,"hello")
            self.assertEqual(rec._device,"cpu")
