"""ExamSprint pure logic, no database: hour allocation and streak (backend/planner.py), .ics export (backend/ical.py)."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import pytest

from backend.ical import CalendarEvent, build_ics
from backend.planner import ExamInput, StudySession, build_plan, study_streak, target_hours

TODAY = date(2026, 12, 14)  # a Monday


def day(offset: int) -> date:
    return TODAY + timedelta(days=offset)


def hours_by_exam(plan) -> dict[str, int]:
    totals = defaultdict(int)
    for session in plan.sessions:
        totals[session.exam_id] += session.hours
    return dict(totals)


def hours_by_day(plan) -> dict[date, int]:
    totals = defaultdict(int)
    for session in plan.sessions:
        totals[session.day] += session.hours
    return dict(totals)


def test_target_hours_grow_with_difficulty():
    assert [target_hours(d) for d in range(1, 6)] == [3, 6, 9, 12, 15]


def test_harder_exam_gets_more_hours():
    exams = [ExamInput("math", "Math", day(10), 5), ExamInput("art", "Art", day(10), 1)]
    plan = build_plan(exams, TODAY)
    assert hours_by_exam(plan) == {"math": 15, "art": 3}
    assert plan.unscheduled == {}


def test_hours_are_only_before_the_exam_day():
    plan = build_plan([ExamInput("math", "Math", day(4), 3)], TODAY)
    assert {s.day for s in plan.sessions} == {day(0), day(1), day(2), day(3)}


def test_hours_are_spread_evenly():
    # 9 hours over 3 days -> 3 hours a day, not 6 + 3.
    plan = build_plan([ExamInput("math", "Math", day(3), 3)], TODAY)
    assert [(s.day, s.hours) for s in plan.sessions] == [(day(0), 3), (day(1), 3), (day(2), 3)]


def test_no_day_exceeds_the_daily_limit():
    exams = [ExamInput("a", "A", day(3), 5), ExamInput("b", "B", day(4), 5), ExamInput("c", "C", day(5), 4)]
    plan = build_plan(exams, TODAY, daily_hours=4)
    assert max(hours_by_day(plan).values()) <= 4


def test_hours_that_do_not_fit_are_reported():
    # Difficulty 5 = 15 hours, but only 2 days x 6 hours = 12 hours are available.
    plan = build_plan([ExamInput("math", "Math", day(2), 5)], TODAY, daily_hours=6)
    assert hours_by_exam(plan) == {"math": 12}
    assert plan.unscheduled == {"math": 3}


def test_nearest_exam_gets_the_free_time_first():
    near = ExamInput("near", "Physics", day(1), 2)  # 6 hours, only today available
    far = ExamInput("far", "History", day(20), 2)
    plan = build_plan([far, near], TODAY, daily_hours=6)
    assert [s for s in plan.sessions if s.day == TODAY] == [StudySession("near", TODAY, 6)]
    assert plan.unscheduled == {}


def test_exam_today_or_in_the_past_is_not_planned():
    exams = [ExamInput("today", "Math", TODAY, 5), ExamInput("past", "Art", day(-3), 2)]
    plan = build_plan(exams, TODAY)
    assert plan.sessions == [] and plan.unscheduled == {}


def test_done_hours_count_and_their_days_are_kept():
    exam = ExamInput("math", "Math", day(5), 2)  # 6 hours in total
    done = [StudySession("math", day(-1), 2), StudySession("math", TODAY, 1)]
    plan = build_plan([exam], TODAY, done=done)
    assert hours_by_exam(plan) == {"math": 3}  # 6 - 2 - 1 still to do
    assert TODAY not in {s.day for s in plan.sessions}  # already has a done session for this exam


def test_done_sessions_of_another_exam_use_up_the_day():
    done = [StudySession("chem", TODAY, 6)]
    plan = build_plan([ExamInput("math", "Math", day(2), 1)], TODAY, daily_hours=6, done=done)
    assert hours_by_day(plan) == {day(1): 3}


def test_plan_is_the_same_every_time():
    exams = [ExamInput("a", "A", day(6), 3), ExamInput("b", "B", day(6), 3), ExamInput("c", "C", day(9), 4)]
    assert build_plan(exams, TODAY, 5) == build_plan(list(reversed(exams)), TODAY, 5)


def test_subjects_are_mixed_within_days():
    # Physics is studied alongside Calculus, not only after Calculus is finished.
    exams = [ExamInput("calc", "Calculus", day(3), 5), ExamInput("phys", "Physics", day(5), 3)]
    plan = build_plan(exams, TODAY, daily_hours=6)
    physics_days = {s.day for s in plan.sessions if s.exam_id == "phys"}
    assert physics_days == {day(0), day(1), day(2), day(3), day(4)}
    assert hours_by_exam(plan) == {"calc": 15, "phys": 9}


def test_every_session_has_at_least_one_hour():
    # Regression: the spreading rule once produced 0-hour sessions (the database CHECK constraint caught it).
    exams = [ExamInput("calc", "Calculus", day(3), 5), ExamInput("phys", "Physics", day(5), 3), ExamInput("art", "Art", day(12), 1)]
    assert all(s.hours >= 1 for s in build_plan(exams, TODAY, daily_hours=6).sessions)


@pytest.mark.parametrize("daily_hours", [0, 13])
def test_daily_limit_must_be_sensible(daily_hours):
    with pytest.raises(ValueError):
        build_plan([], TODAY, daily_hours)


# --- Weekly availability, days off, streak ------------------------------------------------------

def test_weekday_hours_limit_each_day():
    # TODAY is a Monday: Mon 1 h, Tue 0 h, Wed 4 h.
    weekday_hours = [1, 0, 4, 6, 6, 6, 6]
    plan = build_plan([ExamInput("math", "Math", day(3), 2)], TODAY, weekday_hours=weekday_hours)
    assert hours_by_day(plan) == {day(0): 1, day(2): 4}
    assert plan.unscheduled == {"math": 1}


def test_no_study_on_days_off():
    plan = build_plan([ExamInput("math", "Math", day(3), 1)], TODAY, days_off={day(1)})
    assert day(1) not in hours_by_day(plan)
    assert hours_by_exam(plan) == {"math": 3}


@pytest.mark.parametrize("weekday_hours", [[6] * 6, [6, 6, 6, 6, 6, 6, 13], [-1, 6, 6, 6, 6, 6, 6]])
def test_weekday_hours_must_be_valid(weekday_hours):
    with pytest.raises(ValueError):
        build_plan([], TODAY, weekday_hours=weekday_hours)


def test_study_streak():
    assert study_streak(set(), TODAY) == 0
    assert study_streak({day(0), day(-1), day(-2), day(-4)}, TODAY) == 3
    # Nothing done yet today: the streak up to yesterday still counts.
    assert study_streak({day(-1), day(-2)}, TODAY) == 2
    assert study_streak({day(-2)}, TODAY) == 0


# --- Calendar export ----------------------------------------------------------------------------

def test_ics_export_has_all_day_events_and_escapes_text():
    events = [CalendarEvent("exam-1", day(2), "Exam: Math, Part 1; final"), CalendarEvent("study-1", day(0), "Study Math (2h)")]
    ics = build_ics(events, now=datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc))
    assert ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n")
    assert ics.count("BEGIN:VEVENT") == 2
    assert "DTSTART;VALUE=DATE:20261216\r\nDTEND;VALUE=DATE:20261217" in ics
    assert "SUMMARY:Exam: Math\\, Part 1\; final" in ics
    assert ics.index("Study Math") < ics.index("Exam: Math")  # sorted by day


def test_ics_long_lines_are_folded():
    ics = build_ics([CalendarEvent("x", TODAY, "Study " + "Software Engineering " * 6)])
    assert all(len(line.encode()) <= 75 for line in ics.split("\r\n"))
    assert "\r\n " in ics
