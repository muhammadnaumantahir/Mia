import re

WAKE = re.compile(r"^(?:hey[ ,]+mia|ہیلو میا|ہے میا|ہی میا)(?!\w)[ ,.!?،؟۔]*", re.I)

def interpret(text, follow):
    text = text.strip()
    match = WAKE.match(text)
    if not match and not follow:
        return {"action":"idle"}
    command = text[match.end():] if match else text
    if not command:
        return {"action":"listen" if match else "idle"}
    if command.casefold().strip(".!?۔؟") in {"stop listening","stop","بس کرو","رک جاؤ"}:
        return {"action":"stop"}
    return {"action":"ask","text":command}
