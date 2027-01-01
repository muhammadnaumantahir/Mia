from threading import Lock
from mia.integrations.speech.local_desktop.whisper import FasterWhisperBackend
from mia.sps.layers.cognitive.modules.intent_interpretation.voice.wake_phrase import interpret
import os

engine = FasterWhisperBackend(os.getenv("MIA_WHISPER_MODEL","base"))
lock = Lock()

def recognize(audio, language, follow):
    with lock:
        result = engine.transcribe(audio, format="webm", language=None if language=="auto" else language)
    return interpret(result.text, follow)
