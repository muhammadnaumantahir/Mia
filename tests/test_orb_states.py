"""Browser checks that the orb mirrors real runtime state (executing, audio-reactive)."""

import os
import socket
import threading
import time

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")
uvicorn = pytest.importorskip("uvicorn")

from mia.gateway.registry import ProviderRegistry  # noqa: E402
from mia.gateway.service import ModelGateway  # noqa: E402
from mia.observatory.api import create_app  # noqa: E402
from mia.observatory.store import ObservatoryStore  # noqa: E402
from mia.voice.tts import SpeechSynthesisError  # noqa: E402


class NoSpeech:
    available = False

    def list_voices(self):
        raise SpeechSynthesisError("none")

    def synthesize(self, text, *, voice_id=None, rate=175):
        raise SpeechSynthesisError("none")


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("orb")
    os.environ["MIA_DATA_DIR"] = str(tmp / "data")
    app = create_app(
        store=ObservatoryStore(tmp / "obs.sqlite3"),
        gateway=ModelGateway(ProviderRegistry()),
        tts_synthesizer=NoSpeech(),
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    assert server.started
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def page(base):
    with playwright_sync.sync_playwright() as p:
        try:
            browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        except Exception as exc:  # pragma: no cover - environment dependent
            pytest.skip(f"Chromium is not available: {exc}")
        pg = browser.new_page()
        pg.goto(base + "/assistant")
        pg.wait_for_selector(".mia-orb")
        yield pg
        browser.close()


def _state(page):
    return page.evaluate("document.querySelector('.mia-orb').dataset.state")


def test_orb_is_idle_when_nothing_is_happening(page):
    assert _state(page) == "idle"


def test_orb_shows_executing_only_while_an_action_runs(page):
    page.evaluate("miaExecBegin()")
    assert _state(page) == "executing"
    assert page.evaluate("document.getElementById('orbLabel').textContent") == "Working on it"
    page.evaluate("miaExecEnd()")
    assert _state(page) == "idle"
    # An extra end must never leave a negative counter that hides a later real action.
    page.evaluate("miaExecEnd()")
    page.evaluate("miaExecBegin()")
    assert _state(page) == "executing"
    page.evaluate("miaExecEnd()")


def test_orb_follows_real_audio_loudness(page):
    result = page.evaluate(
        """async () => {
          // A real 2-second 440 Hz WAV played from a blob URL, exactly how Mia plays speech.
          const rate = 8000, n = rate * 2, buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
          const w = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
          w(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); w(8, 'WAVEfmt ');
          v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
          v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true);
          v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, n * 2, true);
          for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.sin(2 * Math.PI * 440 * i / rate) * 20000, true);
          const audio = new Audio(URL.createObjectURL(new Blob([buf], {type: 'audio/wav'})));
          const stop = miaMeterStart(audio);
          voiceSpeaking = true; miaOrbSync();
          await audio.play();
          await new Promise(r => setTimeout(r, 600));
          const orb = document.querySelector('.mia-orb');
          const during = {reactive: orb.dataset.reactive, lvl: parseFloat(orb.style.getPropertyValue('--lvl') || '0'), state: orb.dataset.state};
          audio.pause(); stop(); voiceSpeaking = false; miaOrbSync();
          const after = {reactive: orb.dataset.reactive || null, lvl: orb.style.getPropertyValue('--lvl')};
          return {during, after};
        }"""
    )
    assert result["during"]["state"] == "speaking"
    assert result["during"]["reactive"] == "true"
    assert result["during"]["lvl"] > 0.05
    assert result["after"]["reactive"] is None and result["after"]["lvl"] == ""
