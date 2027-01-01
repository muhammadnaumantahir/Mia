"""Rank explicitly saved local notes for a single user message."""

import re

_FILLERS = {
    "is", "to", "it", "my", "in", "of", "on", "an", "as", "کا", "کی", "کو", "کے", "میں",
    "what", "which", "who", "about", "your", "the", "and", "you", "are", "does", "for", "how",
    "میرا", "میرے", "میری", "کیا", "اور", "ہیں", "ہے", "mera", "meri", "kya", "hai", "hain",
}


def terms(text):
    return set(re.findall(r"\w{2,}", text.casefold())) - _FILLERS


def recall(notes, question):
    wanted = terms(question)
    seen = set()
    ranked = []
    for note in notes.splitlines():
        score = len(terms(note) & wanted)
        key = " ".join(note.casefold().split())
        if score and key not in seen:
            seen.add(key)
            ranked.append((score, note.strip()))
    return [note for _, note in sorted(ranked, reverse=True)[:3]]
