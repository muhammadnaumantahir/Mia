"""Female neural voice for Mia, plus a composite synthesizer with offline fallback.

Neural voices come from Microsoft's online Edge text-to-speech service through the
free ``edge-tts`` package. The text Mia speaks is sent to that service, so this is
online-only; set ``MIA_TTS_ENGINE=system`` to keep all speech on this PC. When the
service is unreachable (or the package is missing) Mia falls back to an installed
system voice, preferring a female one, and never pretends the neural voice spoke.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

from .tts import SpeechSynthesisError, SpeechSynthesizer

NEURAL_PREFIX = "neural:"
TIMEOUT_SECONDS = 25.0

# All female. First entry per language is Mia's default voice.
NEURAL_VOICES: tuple[dict[str, Any], ...] = (
    {"id": NEURAL_PREFIX + "en-US-AriaNeural", "name": "Aria (neural)", "gender": "female", "languages": ["en-US"]},
    {"id": NEURAL_PREFIX + "en-US-JennyNeural", "name": "Jenny (neural)", "gender": "female", "languages": ["en-US"]},
    {"id": NEURAL_PREFIX + "en-GB-SoniaNeural", "name": "Sonia (neural)", "gender": "female", "languages": ["en-GB"]},
    {"id": NEURAL_PREFIX + "en-IN-NeerjaNeural", "name": "Neerja (neural)", "gender": "female", "languages": ["en-IN"]},
    {"id": NEURAL_PREFIX + "ur-PK-UzmaNeural", "name": "Uzma (neural, Urdu)", "gender": "female", "languages": ["ur-PK"]},
)


def neural_engine_allowed() -> bool:
    return os.getenv("MIA_TTS_ENGINE", "auto").strip().lower() != "system"


class EdgeNeuralSynthesizer:
    """Synthesize MP3 audio with Microsoft neural voices (online)."""

    @property
    def available(self) -> bool:
        if not neural_engine_allowed():
            return False
        try:
            import edge_tts  # noqa: F401
        except ImportError:
            return False
        return True

    def list_voices(self) -> list[dict[str, Any]]:
        return [dict(voice) for voice in NEURAL_VOICES] if self.available else []

    def synthesize(self, text: str, *, voice_id: str, rate: int = 175) -> bytes:
        if not self.available:
            raise SpeechSynthesisError("The neural voice is not available")
        if not voice_id.startswith(NEURAL_PREFIX):
            raise ValueError("Not a neural voice")
        voice = voice_id[len(NEURAL_PREFIX):]
        if voice not in {v["id"][len(NEURAL_PREFIX):] for v in NEURAL_VOICES}:
            raise ValueError("The selected neural voice is not offered")
        percent = max(-50, min(50, round((rate / 175 - 1) * 100)))
        try:
            return asyncio.run(asyncio.wait_for(self._stream(text, voice, percent), TIMEOUT_SECONDS))
        except Exception as exc:  # noqa: BLE001 - network failures must degrade, not crash
            raise SpeechSynthesisError("The online neural voice could not be reached") from exc

    @staticmethod
    async def _stream(text: str, voice: str, percent: int) -> bytes:
        import edge_tts

        communicate = edge_tts.Communicate(text, voice, rate=f"{percent:+d}%")
        audio = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio.extend(chunk["data"])
        if not audio:
            raise SpeechSynthesisError("The neural voice returned no audio")
        return bytes(audio)


def sniff_audio_type(audio: bytes) -> str:
    if audio[:4] == b"RIFF":
        return "audio/wav"
    return "audio/mpeg"


class MiaVoice:
    """Neural female voices first, installed system voices as the offline fallback.

    ``last_engine`` reports what actually produced the most recent clip so the UI and
    the event log can be truthful about fallback.
    """

    def __init__(self, system: SpeechSynthesizer, neural: EdgeNeuralSynthesizer | None = None) -> None:
        self._system = system
        self._neural = neural or EdgeNeuralSynthesizer()
        self.last_engine = "none"

    @property
    def available(self) -> bool:
        return bool(self._neural.available or self._system.available)

    def list_voices(self) -> list[dict[str, Any]]:
        voices = self._neural.list_voices()
        if self._system.available:
            try:
                voices += self._system.list_voices()
            except SpeechSynthesisError:
                if not voices:
                    raise
        return voices

    def synthesize(self, text: str, *, voice_id: str | None = None, rate: int = 175) -> bytes:
        if voice_id and voice_id.startswith(NEURAL_PREFIX):
            try:
                audio = self._neural.synthesize(text, voice_id=voice_id, rate=rate)
                self.last_engine = "edge-neural"
                return audio
            except SpeechSynthesisError:
                if not self._system.available:
                    raise
                voice_id = self._fallback_system_voice(voice_id)
        if not self._system.available:
            raise SpeechSynthesisError("No speech engine is available")
        audio = self._system.synthesize(text, voice_id=voice_id, rate=rate)
        self.last_engine = "pyttsx3-local"
        return audio

    def _fallback_system_voice(self, neural_id: str) -> str | None:
        from .voice_select import choose_voice

        language = "ur" if "-ur-" in ("-" + neural_id[len(NEURAL_PREFIX):].lower().replace("_", "-")) else "en"
        try:
            return choose_voice(self._system.list_voices(), language=language).voice_id
        except (SpeechSynthesisError, ValueError):
            return None
