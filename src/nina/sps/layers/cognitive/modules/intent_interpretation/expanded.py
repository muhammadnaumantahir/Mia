"""Explicit commands and live-data intents. Consequential commands are manual only."""

import re

FIXED = {
    "apps": "list apps",
    "lock": "lock computer",
    "sleep": "sleep computer",
    "restart": "restart computer",
    "shutdown": "shut down computer",
    "browser_tabs": "browser tabs",
    "browser_read": "browser read",
    "browser_table": "browser table",
    "browser_end": "browser close",
    "browser_visual": "browser visual",
    "providers": "provider health",
    "replan": "replan",
    "brief_off": "cancel daily brief",
    "focus_on": "focus mode on",
    "focus_off": "focus mode off",
    "words": "show vocabulary",
    "jobs": "skill jobs",
    "build": "build next",
    "reply_suggestion": "suggest reply",
}
ARGUMENTS = {
    "launch": "launch app",
    "close_app": "close window",
    "move": "move file",
    "browser_open": "browser open",
    "browser_click": "browser click",
    "browser_fill": "browser fill",
    "browser_select": "browser select",
    "browser_download": "browser download",
    "browser_tab": "browser tab",
    "adaptive": "guide browser",
    "visual_target": "locate on page",
    "correct": "learn word",
    "speak_as": "pronounce",
    "remove_word": "forget word",
    "threshold": "voice sensitivity",
    "remember_fact": "remember fact",
    "brief_time": "schedule daily brief",
    "mail_search": "mail search",
    "mail_message": "mail read",
    "mail_thread": "mail thread",
    "mail_send": "mail send",
    "create_skill": "build skill",
    "approve_skill": "activate skill",
    "cancel_skill": "cancel job",
    "skill_report": "review job",
    "rollback_skill": "rollback skill",
    "run_skill": "use skill",
}
MANUAL = (set(FIXED) | set(ARGUMENTS)) - {
    "browser_read",
    "browser_table",
    "browser_tabs",
    "browser_click",
    "browser_tab",
    "browser_select",
    "browser_open",
    "apps",
    "providers",
    "mail_search",
}


def live_intent(text):
    query = text.strip().rstrip("?.!")
    if re.fullmatch(
        r"(?:what(?:'s| is) |tell me )?(?:the )?(?:latest|today's|today) news|aaj ki (?:khabar|news)(?: batao)?",
        query,
        re.I,
    ):
        return "news", ""
    if re.search(r"(?:unread (?:mail|email)|unread messages in gmail)", query, re.I):
        return "gmail", ""
    if re.search(r"\b(?:next meeting|today.s appointments|agli meeting)\b", query, re.I):
        return "calendar", ""
    weather = re.fullmatch(
        r"(?:what(?:'s| is) (?:the )?)?(?:weather|temperature|forecast) (?:in|for) ([\w .-]+)",
        query,
        re.I,
    )
    if not weather:
        weather = re.fullmatch(
            r"([\w .-]{2,44}) (?:mein|main) (?:aaj )?(?:barish|garmi|mosam|mausam).*", query, re.I
        )
    if weather:
        return "weather", weather[1]
    if re.search(
        r"\b(latest version|current price|today.s price|latest release|latest news about|ka rate aaj)\b",
        query,
        re.I,
    ):
        return "web", query
    if re.fullmatch(r"(?:what is on this page|read this page|yeh page parho)", query, re.I):
        return "browser_read", ""
    if match := re.fullmatch(
        r"(?:open|launch) ([\w .+-]{1,60})|([\w .+-]{1,60}) kholo", query, re.I
    ):
        return "launch", (match[1] or match[2])
    return None


def replace_words(text, words):
    if not words:
        return text
    pattern = (
        r"(?<!\w)(?:"
        + "|".join(re.escape(k) for k in sorted(words, key=len, reverse=True))
        + r")(?!\w)"
    )
    return re.sub(pattern, lambda m: words.get(m[0].casefold(), m[0]), text, flags=re.I)
