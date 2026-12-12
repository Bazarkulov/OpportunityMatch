"""ExamSprint: spreads study hours for upcoming exams across the days before them.

The algorithm, in plain words:
1. Each exam needs `difficulty x HOURS_PER_DIFFICULTY` hours in total (difficulty 1-5, so 3-15 hours).
   Hours already marked as done count towards that total.
2. The hours go on the days from today up to the day before the exam (never on the exam day itself).
3. Exams are planned in date order, so the nearest exam gets the free time first.
4. Each hour goes to the day in the exam's window where that subject has the fewest hours so far;
   among those, the least busy day, then the earlier one. So every subject is studied across its
   whole window ("Mon: Math 2h, Physics 1h") instead of in one block or crammed at the end.
5. No day gets more than `daily_hours`. Hours that do not fit are reported as unscheduled, so the
   student knows to study longer per day or that the exam is too close.

It is a pure function (no database), which keeps it easy to test.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

HOURS_PER_DIFFICULTY = 3
DEFAULT_DAILY_HOURS = 6
MAX_DAILY_HOURS = 12


@dataclass(frozen=True)
class ExamInput:
    id: str
    subject: str
    exam_date: date
    difficulty: int


@dataclass(frozen=True)
class StudySession:
    exam_id: str
    day: date
    hours: int


@dataclass
class Plan:
    sessions: list[StudySession] = field(default_factory=list)
    unscheduled: dict[str, int] = field(default_factory=dict)  # exam id -> hours that did not fit


def target_hours(difficulty: int) -> int:
    return difficulty * HOURS_PER_DIFFICULTY


def build_plan(exams: list[ExamInput], today: date, daily_hours: int = DEFAULT_DAILY_HOURS,
               done: list[StudySession] = ()) -> Plan:
    """Plan the remaining study hours. `done` are completed sessions, which stay as they are."""
    if not 1 <= daily_hours <= MAX_DAILY_HOURS:
        raise ValueError(f"daily_hours must be between 1 and {MAX_DAILY_HOURS}")

    load: dict[date, int] = defaultdict(int)  # hours already planned per day
    done_hours: dict[str, int] = defaultdict(int)
    done_days: set[tuple[str, date]] = set()
    for session in done:
        done_hours[session.exam_id] += session.hours
        done_days.add((session.exam_id, session.day))
        if session.day >= today:
            load[session.day] += session.hours

    plan = Plan()
    for exam in sorted(exams, key=lambda e: (e.exam_date, -e.difficulty, e.subject.lower(), e.id)):
        if exam.exam_date <= today:
            continue  # the exam is today or over: nothing left to plan
        remaining = max(0, target_hours(exam.difficulty) - done_hours[exam.id])
        window = [today + timedelta(days=offset) for offset in range((exam.exam_date - today).days)]
        window = [day for day in window if (exam.id, day) not in done_days]

        placed: dict[date, int] = defaultdict(int)
        for _ in range(remaining):
            free_days = [day for day in window if load.get(day, 0) < daily_hours]
            if not free_days:
                break
            # .get, not [], so looking at a day does not add an empty (0-hour) session for it.
            day = min(free_days, key=lambda d: (placed.get(d, 0), load.get(d, 0), d))
            load[day] += 1
            placed[day] += 1

        plan.sessions += [StudySession(exam.id, day, hours) for day, hours in sorted(placed.items())]
        missing = remaining - sum(placed.values())
        if missing:
            plan.unscheduled[exam.id] = missing
    plan.sessions.sort(key=lambda s: (s.day, s.exam_id))
    return plan
