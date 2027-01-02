from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import numpy as np
from fastapi.testclient import TestClient
from mia.app import app
from mia.application import speaker
from mia.integrations.speech.local_desktop import voice_id as v


class Speaker(TestCase):
    def test_local_profile(self):
        home=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.multiple(v,DIR=home,PRINT=home/"owner.npy",MODEL=home/"model"))
        v._owner.cache_clear()
        self.addCleanup(v._owner.cache_clear)
        v.MODEL.touch()
        signal=np.ones(32000,dtype=np.float32)
        self.assertEqual(v.fbank(signal).shape[1],80)
        api=TestClient(app,headers={"X-Mia-Voice":"1"})
        with patch.object(speaker,"decode",return_value=signal),patch.object(v,"embed",return_value=np.array([1.,0.])) as embed:
            self.assertTrue(api.post("/api/speaker",json=["YQ=="]*3).json()["enabled"])
            self.assertTrue(speaker.accepted(b"test"))
            embed.return_value=np.array([0.,1.])
            self.assertFalse(speaker.accepted(b"test"))
            v.MODEL.unlink()
            self.assertFalse(speaker.accepted(b"test"))
            self.assertFalse(api.post("/api/speaker",json=[]).json()["enabled"])
            self.assertTrue(speaker.accepted(b"test"))
