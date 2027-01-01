"""Prepare local calendar events and mail handoffs without sending messages."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import re
from urllib.parse import quote, urlencode

FORMAT = "%Y-%m-%dT%H:%M"


def recipient(address):
    if not re.fullmatch(r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", address):
        raise ValueError("Enter one email address.")
    return address


def mail(address, subject, body):
    if not subject.strip() or not subject.isprintable():
        raise ValueError("Enter a single-line subject.")
    query = urlencode({"subject": subject, "body": body}, quote_via=quote)
    url = "mailto:" + recipient(address) + "?" + query
    if len(url) > 1900:
        raise ValueError("Shorten the email before opening your mail app.")
    return url


def fold(line):
    parts = [""]
    for char in line:
        if len((parts[-1] + char).encode()) > 75:
            parts.append(" ")
        parts[-1] += char
    return "\r\n".join(parts)


def escape(value):
    return (
        value.replace("\\", "\\\\")
        .replace("\r", "")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def calendar(title, start, minutes, details, attendee=""):
    if not title.strip() or not title.isprintable() or not 1 <= minutes <= 1440:
        raise ValueError("Enter an event title and duration of 1–1440 minutes.")
    try:
        when = datetime.strptime(start, FORMAT)
        end = when + timedelta(minutes=minutes)
    except (ValueError, OverflowError):
        raise ValueError("Use local date and time YYYY-MM-DD HH:MM.") from None
    uid = sha256(repr((title, when, attendee)).encode()).hexdigest()[:32]
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Mia//Agenda//EN",
        "BEGIN:VEVENT",
        f"UID:{uid}@mia.local",
        datetime.now(timezone.utc).strftime("DTSTAMP:%Y%m%dT%H%M%SZ"),
        when.strftime("DTSTART:%Y%m%dT%H%M%S"),
        end.strftime("DTEND:%Y%m%dT%H%M%S"),
        "SUMMARY:" + escape(title),
        "DESCRIPTION:" + escape(details),
    ]
    if attendee:
        lines.append("ATTENDEE:mailto:" + recipient(attendee))
    return "\r\n".join(map(fold, lines + ["END:VEVENT", "END:VCALENDAR", ""]))

