"""Deliberately anchored intents. No model output or document is a command."""

import re

ALIASES = {
    "Calculator": "open calculator|calculator kholo",
    "Notepad": "open notepad|notepad kholo",
    "time": "what time is it|time|waqt batao|kitne bajay hain",
    "health": "pc health|system status|battery status|battery kitni hai|computer ki halat",
    "volume_up": "volume up|awaaz barhao|awaz barhao",
    "volume_down": "volume down|awaaz kam karo|awaaz kam kar do|awaz kam karo",
    "mute": "toggle mute|mute|awaaz band karo",
    "play": "play pause|pause music|play music|music roko",
    "next": "next song|agla gana",
    "previous": "previous song|pichla gana",
    "clipboard": "read clipboard|clipboard parho",
    "brief": "morning briefing|morning brief|subah ki report",
    "news": "latest news|aaj ki khabrein",
    "gmail": "unread email|check gmail",
    "calendar": "today's calendar|check calendar",
    "disconnect": "disconnect google",
    "enroll": "learn my voice",
    "forget": "forget my voice",
    "palm": "watch for open palm",
    "float": "floating assistant",
    "windows": "list windows|pilot windows",
    "help": "desktop tools|pilot help",
}
WORDS = {word: key for key, expressions in ALIASES.items() for word in expressions.split("|")}
PREFIX = {
    "Website": "open website|website kholo",
    "find": "find file|file dhoondo",
    "web": "web search|search the web for|web par dhoondo",
    "weather": "weather in|mausam",
    "camera": "camera|webcam",
    "screen": "read screen|screen dekho",
    "inspect": "pilot inspect",
    "maximize": "pilot maximize",
    "minimize": "pilot minimize",
    "restore": "pilot restore",
    "focus": "pilot focus",
    "point": "pilot point",
    "click": "pilot click",
    "tab": "pilot tab",
    "page": "pilot read",
    "draft": "gmail draft",
    "event": "calendar add",
}


def parse(text):
    if len(text) > 500 or not text.isprintable():
        return None
    line = re.sub(r"^(?:hey )?nina[, ]+", "", text.strip(), flags=re.I)
    low = line.casefold()
    if low.rstrip("?.!") in WORDS:
        return WORDS[low.rstrip("?.!")], ""
    match = re.fullmatch(r"(?:set )?(brightness|volume|awaaz) (100|[0-9]{1,2})%?", low.rstrip("."))
    if match:
        return ("brightness" if match[1] == "brightness" else "volume"), match[2]
    for key, patterns in PREFIX.items():
        for prefix in patterns.split("|"):
            if low.startswith(prefix + " ") and line[len(prefix) :].strip():
                return key, line[len(prefix) :].strip()
    return None
