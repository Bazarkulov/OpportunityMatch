"""Calendar export (iCalendar / .ics, RFC 5545) of the study plan.

Exams and study sessions become all-day events, so the file can be imported into Google Calendar,
Apple Calendar or Outlook. Sessions are all-day because the planner assigns hours, not clock times.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone


@dataclass(frozen=True)
class CalendarEvent:
    uid: str
    day: date
    summary: str
    description: str = ""


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> list[str]:
    """Lines longer than 75 bytes continue on the next line, which starts with a space (RFC 5545 3.1)."""
    parts, current = [], ""
    for char in line:
        limit = 75 if not parts else 74  # continuation lines lose one byte to the leading space
        if len((current + char).encode("utf-8")) > limit:
            parts.append(current)
            current = ""
        current += char
    parts.append(current)
    return [parts[0]] + [" " + part for part in parts[1:]]


def build_ics(events: list[CalendarEvent], now: datetime | None = None) -> str:
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StudentHub//ExamSprint//EN",
             "CALSCALE:GREGORIAN", "X-WR-CALNAME:StudentHub study plan"]
    for event in sorted(events, key=lambda e: (e.day, e.summary)):
        lines += [
            "BEGIN:VEVENT",
            f"UID:{event.uid}@studenthub",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{event.day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{event.day + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_escape(event.summary)}",
        ]
        if event.description:
            lines.append(f"DESCRIPTION:{_escape(event.description)}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "".join(folded + "\r\n" for line in lines for folded in _fold(line))
