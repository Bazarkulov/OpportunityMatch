"""Calendar export (iCalendar / .ics, RFC 5545), for Google Calendar, Apple Calendar or Outlook.

Items without a clock time (exams, study sessions, deadlines) become all-day events; to-do tasks with a
start time become timed events in "floating" local time (no time zone), as the student entered them.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone


@dataclass(frozen=True)
class CalendarEvent:
    uid: str
    day: date
    summary: str
    description: str = ""
    start_time: time | None = None
    end_time: time | None = None  # without it, a timed event lasts one hour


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
             "CALSCALE:GREGORIAN", "X-WR-CALNAME:StudentHub"]
    for event in sorted(events, key=lambda e: (e.day, e.start_time or time.min, e.summary)):
        lines += ["BEGIN:VEVENT", f"UID:{event.uid}@studenthub", f"DTSTAMP:{stamp}"]
        if event.start_time:
            start = datetime.combine(event.day, event.start_time)
            end = datetime.combine(event.day, event.end_time) if event.end_time else start + timedelta(hours=1)
            lines += [f"DTSTART:{start:%Y%m%dT%H%M%S}", f"DTEND:{end:%Y%m%dT%H%M%S}"]
        else:
            lines += [f"DTSTART;VALUE=DATE:{event.day:%Y%m%d}", f"DTEND;VALUE=DATE:{event.day + timedelta(days=1):%Y%m%d}"]
        lines.append(f"SUMMARY:{_escape(event.summary)}")
        if event.description:
            lines.append(f"DESCRIPTION:{_escape(event.description)}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "".join(folded + "\r\n" for line in lines for folded in _fold(line))
