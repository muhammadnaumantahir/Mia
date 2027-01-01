"""Match only a leading wake phrase. Keep the rest of the question intact."""
import re
import unicodedata

_WAKE = re.compile(
    r"^\s*(?:hey|ہے|ہیے|ہی|हे|हेय)[\s,،.!\-–—]+(?:nina|neena|نینا|نِینا|नीना|निना)"
    r"(?=$|[\s,،.:!?؟۔।\-–—])[\s,،.:!?؟۔।\-–—]*(.*)$",
    re.I | re.S,
)


def wake_request(text):
    match = _WAKE.match(unicodedata.normalize("NFC", text))
    return match[1].strip() if match else None


def stop_request(text):
    return text.casefold().strip(" .!?,،؟۔।") in {
        "stop", "pause", "quiet", "stop please", "ruk jao", "ruko", "bas",
        "رکو", "بس", "رک جاؤ", "رک جاو", "خاموش", "روکو", "रुको", "बस", "रुक जाओ",
    }
