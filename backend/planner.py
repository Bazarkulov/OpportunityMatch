"""ExamSprint: spreads study hours for upcoming exams across the days before them.

The algorithm, in plain words:
1. Each exam needs `difficulty x HOURS_PER_DIFFICULTY` hours in total (difficulty 1-5, so 3-15 hours).
   Hours already marked as done count towards that total.
2. The hours go on the days from today up to the day before the exam (never on the exam day itself).
3. Exams are planned in date order, so the nearest exam gets the free time first.
4. Each hour goes to the day in the exam's window where that subject has the fewest hours so far;
   among those, the least busy day, then the earlier one. So every subject is studied across its
   whole window ("Mon: Math 2h, Physics 1h") instead of in one block or crammed at the end.
5. No day gets more than the student can study that day: their hours for that weekday
   (`weekday_hours`, e.g. Mon 2 h, Sat 8 h) or one `daily_hours` limit, and 0 on a day off.
   Hours that do not fit are reported as unscheduled, so the student knows to add study time
   or that the exam is too close.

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
    importance: int = 3


@dataclass(frozen=True)
class StudySession:
    exam_id: str
    day: date
    hours: int


@dataclass
class Plan:
    sessions: list[StudySession] = field(default_factory=list)
    unscheduled: dict[str, int] = field(default_factory=dict)  # exam id -> hours that did not fit
    recommendations: dict[str, int] = field(default_factory=dict)  # exam id -> suggested extra hours


def target_hours(difficulty: int) -> int:
    return difficulty * HOURS_PER_DIFFICULTY


def target_hours_for_exam(exam: ExamInput) -> int:
    """Difficulty sets baseline; importance changes preparation time by up to 40%."""
    return round(target_hours(exam.difficulty) * (1 + 0.1 * (exam.importance - 3)))


def build_plan(exams: list[ExamInput], today: date, daily_hours: int = DEFAULT_DAILY_HOURS,
               done: list[StudySession] = (), *, weekday_hours: list[int] | None = None,
               days_off: frozenset[date] | set[date] = frozenset(), daily_limit: int | None = None) -> Plan:
    """Plan the remaining study hours. `done` are completed sessions, which stay as they are.

    `weekday_hours` (7 values, Monday first) replaces the single `daily_hours` limit when given."""
    if not 1 <= daily_hours <= MAX_DAILY_HOURS:
        raise ValueError(f"daily_hours must be between 1 and {MAX_DAILY_HOURS}")
    if weekday_hours is not None and (len(weekday_hours) != 7 or not all(0 <= h <= MAX_DAILY_HOURS for h in weekday_hours)):
        raise ValueError(f"weekday_hours must be 7 values between 0 and {MAX_DAILY_HOURS}")
    if daily_limit is not None and not 1 <= daily_limit <= MAX_DAILY_HOURS:
        raise ValueError(f"daily_limit must be between 1 and {MAX_DAILY_HOURS}")
    if any(not 1 <= exam.difficulty <= 5 or not 1 <= exam.importance <= 5 for exam in exams):
        raise ValueError("exam difficulty and importance must be between 1 and 5")

    def capacity(day: date) -> int:
        if day in days_off:
            return 0
        configured = weekday_hours[day.weekday()] if weekday_hours is not None else daily_hours
        return min(configured, daily_limit) if daily_limit is not None else configured

    load: dict[date, int] = defaultdict(int)  # hours already planned per day
    done_hours: dict[str, int] = defaultdict(int)
    done_days: set[tuple[str, date]] = set()
    for session in done:
        done_hours[session.exam_id] += session.hours
        done_days.add((session.exam_id, session.day))
        if session.day >= today:
            load[session.day] += session.hours

    plan = Plan()
    for exam in sorted(exams, key=lambda e: ((e.exam_date - today).days / e.importance, e.exam_date, -e.importance, -e.difficulty, e.subject.lower(), e.id)):
        if exam.exam_date <= today:
            continue  # the exam is today or over: nothing left to plan
        target = target_hours_for_exam(exam)
        remaining = max(0, target - done_hours[exam.id])
        window = [today + timedelta(days=offset) for offset in range((exam.exam_date - today).days)]
        window = [day for day in window if (exam.id, day) not in done_days]

        placed: dict[date, int] = defaultdict(int)
        for _ in range(remaining):
            free_days = [day for day in window if load.get(day, 0) < capacity(day)]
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
        scheduled_or_done = done_hours[exam.id] + sum(placed.values())
        if (exam.exam_date - today).days <= 7 and target and scheduled_or_done / target < 0.6:
            plan.recommendations[exam.id] = max(1, target - scheduled_or_done)
    plan.sessions.sort(key=lambda s: (s.day, s.exam_id))
    return plan


def study_streak(study_days: set[date], today: date) -> int:
    """Days in a row with at least one session done, ending today (or yesterday, if nothing is done
    today yet, so the streak does not look broken in the morning)."""
    day = today if today in study_days else today - timedelta(days=1)
    streak = 0
    while day in study_days:
        streak += 1
        day -= timedelta(days=1)
    return streak
