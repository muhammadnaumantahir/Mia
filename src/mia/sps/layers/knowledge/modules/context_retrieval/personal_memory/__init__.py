import re
from .store import LocalFactStore, TRUST_TRUSTED

def recall(query):
    words = set(re.findall(r"\w{3,}",query.casefold()))
    scored = []
    for item in LocalFactStore().list():
        if item.trust != TRUST_TRUSTED:
            continue
        score = len(words.intersection(re.findall(r"\w{3,}",item.text.casefold())))
        if score:
            scored.append((score,item.text[:300]))
    return [text for _,text in sorted(scored, reverse=True)[:3]]
