import pytest

from mia.voice.neural import (
    NEURAL_PREFIX,
    EdgeNeuralSynthesizer,
    MiaVoice,
    sniff_audio_type,
)
from mia.voice.tts import SpeechSynthesisError
from mia.voice.voice_select import choose_voice, is_female_voice

WAV = b"RIFF" + b"\0" * 4 + b"WAVE" + b"\0" * 40


class FakeSystem:
    available = True

    def __init__(self, voices=None):
        self.voices = voices if voices is not None else [
            {"id": "m", "name": "David", "gender": None, "languages": ["en-US"]},
            {"id": "z", "name": "Microsoft Zira", "gender": None, "languages": ["en-US"]},
        ]
        self.used = None

    def list_voices(self):
        return self.voices

    def synthesize(self, text, *, voice_id=None, rate=175):
        self.used = voice_id
        return WAV


class FakeNeural(EdgeNeuralSynthesizer):
    def __init__(self, fail=False):
        self.fail = fail

    @property
    def available(self):
        return True

    def synthesize(self, text, *, voice_id, rate=175):
        if self.fail:
            raise SpeechSynthesisError("offline")
        return b"ID3mp3"


def test_default_voice_is_female_neural_for_english_and_urdu():
    voices = MiaVoice(FakeSystem(), FakeNeural()).list_voices()
    en = choose_voice(voices, language="en")
    ur = choose_voice(voices, language="ur")
    assert en.voice_id == NEURAL_PREFIX + "en-US-AriaNeural"
    assert ur.voice_id == NEURAL_PREFIX + "ur-PK-UzmaNeural"


def test_neural_audio_is_labelled_truthfully():
    voice = MiaVoice(FakeSystem(), FakeNeural())
    audio = voice.synthesize("hi", voice_id=NEURAL_PREFIX + "en-US-AriaNeural")
    assert voice.last_engine == "edge-neural" and sniff_audio_type(audio) == "audio/mpeg"


def test_offline_falls_back_to_female_system_voice():
    system = FakeSystem()
    voice = MiaVoice(system, FakeNeural(fail=True))
    audio = voice.synthesize("hi", voice_id=NEURAL_PREFIX + "en-US-AriaNeural")
    assert voice.last_engine == "pyttsx3-local" and system.used == "z"
    assert sniff_audio_type(audio) == "audio/wav"


def test_no_engine_at_all_raises():
    voice = MiaVoice(FakeSystem(), FakeNeural(fail=True))
    voice._system.available = False
    with pytest.raises(SpeechSynthesisError):
        voice.synthesize("hi", voice_id=NEURAL_PREFIX + "en-US-AriaNeural")


def test_system_engine_choice_disables_neural(monkeypatch):
    monkeypatch.setenv("MIA_TTS_ENGINE", "system")
    assert EdgeNeuralSynthesizer().available is False
    assert EdgeNeuralSynthesizer().list_voices() == []


def test_unknown_neural_voice_rejected():
    with pytest.raises(ValueError):
        EdgeNeuralSynthesizer().synthesize("x", voice_id=NEURAL_PREFIX + "evil")


def test_system_female_preferred_by_name():
    voices = FakeSystem().voices
    assert is_female_voice(voices[1]) and not is_female_voice(voices[0])
    assert choose_voice(voices, language="en").voice_id == "z"
