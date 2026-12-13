"""ExamSprint study planner: exams, study plan, availability, calendar export and statistics."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.ical import CalendarEvent, build_ics
from backend.models import DayOff, Exam, StudySettings, StudyTask, User, WeeklyAvailability, utcnow
from backend.routers.courses import find_course, get_or_create_course
from backend.planner import DEFAULT_DAILY_HOURS, ExamInput, StudySession, build_plan, study_streak, target_hours_for_exam
from backend.schemas import (AvailabilityOut, AvailabilityUpdate, DayOffCreate, DayOffOut, ExamCreate, ExamOut,
                             ExamUpdate, PlanOut, PlanRequest, StatsOut, TaskUpdate)

router = APIRouter(prefix="/api/planner", tags=["study planner"])

MAX_DAYS_AHEAD = 365


# --- Helpers -------------------------------------------------------------------------------------

def resolve_today(value: date | None) -> date:
    """The student's local date. The server may run in another time zone (Render uses UTC),
    so the browser sends its own date; it may differ from the server's by at most one day."""
    server_today = date.today()
    if value is None:
        return server_today
    if abs((value - server_today).days) > 1:
        raise HTTPException(422, "today must be within one day of the server date")
    return value


def check_future_date(value: date, today: date, label: str) -> None:
    if value < today:
        raise HTTPException(422, f"The {label} has already passed")
    if value > today + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(422, f"The {label} must be within one year")


def find_owned(db: Session, model, object_id: str, user: User, label: str):
    try:
        UUID(object_id)
    except ValueError:
        raise HTTPException(404, f"{label} not found")
    row = db.get(model, object_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, f"{label} not found")
    return row


def user_exams(db: Session, user: User) -> list[Exam]:
    return list(db.scalars(select(Exam).where(Exam.user_id == user.id).order_by(Exam.exam_date, Exam.subject)))


def user_tasks(db: Session, user: User) -> list[StudyTask]:
    return list(db.scalars(select(StudyTask).where(StudyTask.user_id == user.id).order_by(StudyTask.day)))


def user_days_off(db: Session, user: User) -> list[DayOff]:
    return list(db.scalars(select(DayOff).where(DayOff.user_id == user.id).order_by(DayOff.day)))


def weekday_hours(db: Session, user: User) -> list[int]:
    hours = [DEFAULT_DAILY_HOURS] * 7
    for row in db.scalars(select(WeeklyAvailability).where(WeeklyAvailability.user_id == user.id)):
        hours[row.weekday] = row.hours
    return hours


def settings_for(db: Session, user: User) -> StudySettings:
    settings = db.get(StudySettings, user.id)
    if settings is None:
        settings = StudySettings(user_id=user.id)
        db.add(settings)
    return settings


def plan_signature(db: Session, user: User, daily_hours: int | None, daily_limit: int | None = None) -> str:
    """Fingerprint of everything a plan is generated from. If it differs from the one stored at
    generation time, the plan is outdated."""
    inputs = {
        "exams": [[e.id, e.exam_date.isoformat(), e.difficulty, e.importance] for e in user_exams(db, user)],
        "hours": [min(daily_hours or DEFAULT_DAILY_HOURS, daily_limit or 12)] * 7 if daily_hours else [min(h, daily_limit or 12) for h in weekday_hours(db, user)],
        "days_off": [d.day.isoformat() for d in user_days_off(db, user)],
    }
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def exam_out(exam: Exam, tasks: list[StudyTask], today: date) -> dict:
    planned = sum(t.hours for t in tasks)
    done = sum(t.hours for t in tasks if t.done)
    upcoming = exam.exam_date > today
    return {
        "id": exam.id, "subject": exam.subject, "course_id": exam.course_id,
        "exam_date": exam.exam_date, "difficulty": exam.difficulty, "importance": exam.importance,
        "days_left": (exam.exam_date - today).days,
        "target_hours": target_hours_for_exam(ExamInput(exam.id, exam.subject, exam.exam_date, exam.difficulty, exam.importance)),
        "planned_hours": planned, "done_hours": done,
        "unscheduled_hours": max(0, target_hours_for_exam(ExamInput(exam.id, exam.subject, exam.exam_date, exam.difficulty, exam.importance)) - planned) if upcoming else 0,
    }


def recommendations(db: Session, user: User, today: date) -> list[str]:
    """Flag near exams with less than 60% of preparation hours covered by the current schedule."""
    all_tasks = tasks_by_exam(user_tasks(db, user))
    messages = []
    for exam in user_exams(db, user):
        days_left = (exam.exam_date - today).days
        if not 0 <= days_left <= 7:
            continue
        target = target_hours_for_exam(ExamInput(exam.id, exam.subject, exam.exam_date, exam.difficulty, exam.importance))
        covered = sum(t.hours for t in all_tasks[exam.id])
        if target and covered / target < 0.6:
            messages.append(f"{exam.subject}: {target - covered} h of preparation are not yet scheduled before the exam.")
    return messages


def tasks_by_exam(tasks: list[StudyTask]) -> dict[str, list[StudyTask]]:
    grouped: dict[str, list[StudyTask]] = defaultdict(list)
    for task in tasks:
        grouped[task.exam_id].append(task)
    return grouped


def plan_out(db: Session, user: User, today: date) -> dict:
    exams = user_exams(db, user)
    tasks = user_tasks(db, user)
    by_exam = tasks_by_exam(tasks)
    settings = db.get(StudySettings, user.id)
    break_duration = settings.break_minutes if settings else 10
    exam_order = {exam.id: index for index, exam in enumerate(exams)}

    by_day: dict[date, list[StudyTask]] = defaultdict(list)
    for task in tasks:
        by_day[task.day].append(task)
    days = []
    for day in sorted(by_day):
        day_tasks = sorted(by_day[day], key=lambda t: exam_order.get(t.exam_id, 0))
        days.append({
            "day": day,
            "total_hours": sum(t.hours for t in day_tasks),
            "break_minutes": max(0, sum(t.hours for t in day_tasks) - 1) * break_duration,
            "tasks": [{"id": t.id, "exam_id": t.exam_id, "subject": t.exam.subject, "day": t.day, "hours": t.hours,
                       "done": t.done, "missed": t.day < today and not t.done} for t in day_tasks],
        })

    generated = settings is not None and settings.plan_signature is not None
    has_upcoming = any(exam.exam_date > today for exam in exams)
    outdated = has_upcoming and (not generated or settings.plan_signature != plan_signature(db, user, settings.plan_daily_hours, settings.daily_limit if settings else 6))

    total = sum(t.hours for t in tasks)
    done = sum(t.hours for t in tasks if t.done)
    return {
        "today": today,
        "exams": [exam_out(exam, by_exam[exam.id], today) for exam in exams],
        "days": days,
        "days_off": [d.day for d in user_days_off(db, user)],
        "progress": {"done_hours": done, "total_hours": total, "percent": round(100 * done / total) if total else 0},
        "generated": generated,
        "outdated": outdated,
        "daily_limit": settings.daily_limit if settings else 6,
        "break_minutes": settings.break_minutes if settings else 10,
        "recommendations": recommendations(db, user, today),
    }


def regenerate(db: Session, user: User, today: date, daily_hours: int | None = None) -> None:
    """Replace open work with a fresh plan while retaining every completed session."""
    exams = user_exams(db, user)
    settings = settings_for(db, user)
    plan = build_plan(
        [ExamInput(e.id, e.subject, e.exam_date, e.difficulty, e.importance) for e in exams], today,
        daily_hours or DEFAULT_DAILY_HOURS,
        [StudySession(t.exam_id, t.day, t.hours) for t in user_tasks(db, user) if t.done],
        weekday_hours=None if daily_hours else weekday_hours(db, user),
        days_off={d.day for d in user_days_off(db, user)},
        daily_limit=settings.daily_limit,
    )
    db.execute(delete(StudyTask).where(StudyTask.user_id == user.id, StudyTask.done.is_(False)))
    db.add_all(StudyTask(user_id=user.id, exam_id=s.exam_id, day=s.day, hours=s.hours) for s in plan.sessions)
    settings.plan_signature = plan_signature(db, user, daily_hours, settings.daily_limit)
    settings.plan_daily_hours = daily_hours
    settings.plan_generated_at = utcnow()
    db.commit()


# --- Exams ---------------------------------------------------------------------------------------

@router.get("/exams", response_model=list[ExamOut])
def list_exams(today: date | None = Query(None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return plan_out(db, user, resolve_today(today))["exams"]


@router.post("/exams", response_model=ExamOut, status_code=201)
def add_exam(body: ExamCreate, today: date | None = Query(None),
             user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = resolve_today(today)
    check_future_date(body.exam_date, today, "exam date")
    course = None
    if body.course_id:
        course = find_course(db, user, body.course_id)
    elif body.new_course:
        course = get_or_create_course(db, user, body.new_course)
    exam = Exam(user_id=user.id, subject=course.name if course else body.subject, course_id=course.id if course else None,
                exam_date=body.exam_date, difficulty=body.difficulty, importance=body.importance)
    db.add(exam)
    db.commit()
    return exam_out(exam, [], today)


@router.patch("/exams/{exam_id}", response_model=ExamOut)
def update_exam(exam_id: str, body: ExamUpdate, today: date | None = Query(None),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Edit an exam. Sessions not done yet that fall on or after a new, earlier exam date are removed;
    the plan is then marked outdated until it is generated again."""
    today = resolve_today(today)
    exam = find_owned(db, Exam, exam_id, user, "Exam")
    if body.exam_date is not None and body.exam_date != exam.exam_date:
        check_future_date(body.exam_date, today, "exam date")
        exam.exam_date = body.exam_date
        db.execute(delete(StudyTask).where(StudyTask.exam_id == exam.id, StudyTask.done.is_(False),
                                           StudyTask.day >= body.exam_date))
    if sum(x is not None for x in (body.subject, body.course_id, body.new_course)) > 1:
        raise HTTPException(422, "Choose a course, add a new course, or enter a subject")
    if body.course_id is not None or body.new_course is not None:
        course = find_course(db, user, body.course_id) if body.course_id else get_or_create_course(db, user, body.new_course.strip())
        exam.course_id, exam.subject = course.id, course.name
    elif body.subject is not None:
        exam.subject = " ".join(body.subject.split())
        exam.course_id = None
    if body.difficulty is not None:
        exam.difficulty = body.difficulty
    if body.importance is not None:
        exam.importance = body.importance
    db.commit()
    db.expire_all()
    return exam_out(exam, list(exam.tasks), today)


@router.delete("/exams/{exam_id}", status_code=204)
def delete_exam(exam_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(find_owned(db, Exam, exam_id, user, "Exam"))
    db.commit()


# --- Plan ----------------------------------------------------------------------------------------

@router.get("/plan", response_model=PlanOut)
def get_plan(today: date | None = Query(None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = resolve_today(today)
    if any(task.day < today and not task.done for task in user_tasks(db, user)):
        regenerate(db, user, today)
    return plan_out(db, user, today)


@router.post("/plan", response_model=PlanOut)
def generate_plan(body: PlanRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Replace every session that is not done yet with a fresh plan. Done sessions are kept and
    count towards each exam's hours; missed sessions are dropped and their hours planned again.
    Uses the student's weekly availability and days off, or one `daily_hours` limit if given."""
    today = resolve_today(body.today)
    regenerate(db, user, today, body.daily_hours)
    return plan_out(db, user, today)


@router.patch("/tasks/{task_id}", response_model=PlanOut)
def update_task(task_id: str, body: TaskUpdate, today: date | None = Query(None),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Mark a study session done or not done; answers with the updated plan and progress."""
    task = find_owned(db, StudyTask, task_id, user, "Study session")
    task.done = body.done
    task.done_at = utcnow() if body.done else None
    db.commit()
    return plan_out(db, user, resolve_today(today))


# --- Availability --------------------------------------------------------------------------------

def availability_out(db: Session, user: User) -> dict:
    settings = db.get(StudySettings, user.id)
    return {"weekday_hours": weekday_hours(db, user),
            "days_off": [{"id": d.id, "day": d.day, "reason": d.reason} for d in user_days_off(db, user)],
            "daily_limit": settings.daily_limit if settings else 6,
            "break_minutes": settings.break_minutes if settings else 10}


@router.get("/availability", response_model=AvailabilityOut)
def get_availability(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return availability_out(db, user)


@router.put("/availability", response_model=AvailabilityOut)
def set_availability(body: AvailabilityUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(delete(WeeklyAvailability).where(WeeklyAvailability.user_id == user.id))
    db.add_all(WeeklyAvailability(user_id=user.id, weekday=weekday, hours=hours)
               for weekday, hours in enumerate(body.weekday_hours))
    settings = settings_for(db, user)
    settings.daily_limit = body.daily_limit
    settings.break_minutes = body.break_minutes
    db.commit()
    return availability_out(db, user)


@router.post("/days-off", response_model=DayOffOut, status_code=201)
def add_day_off(body: DayOffCreate, today: date | None = Query(None),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_future_date(body.day, resolve_today(today), "day")
    if db.scalar(select(DayOff).where(DayOff.user_id == user.id, DayOff.day == body.day)) is not None:
        raise HTTPException(409, "That day is already a day off")
    reason = " ".join(body.reason.split()) if body.reason else None
    day_off = DayOff(user_id=user.id, day=body.day, reason=reason or None)
    db.add(day_off)
    db.commit()
    return {"id": day_off.id, "day": day_off.day, "reason": day_off.reason}


@router.delete("/days-off/{day_off_id}", status_code=204)
def delete_day_off(day_off_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(find_owned(db, DayOff, day_off_id, user, "Day off"))
    db.commit()


# --- Calendar export and statistics --------------------------------------------------------------

@router.get("/calendar.ics")
def export_calendar(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The plan as an .ics file for Google Calendar, Apple Calendar or Outlook."""
    events = [CalendarEvent(f"exam-{e.id}", e.exam_date, f"Exam: {e.subject}", f"Difficulty {e.difficulty} of 5")
              for e in user_exams(db, user)]
    events += [CalendarEvent(f"study-{t.id}", t.day, f"Study {t.exam.subject} ({t.hours}h)",
                             f"Study session for the {t.exam.subject} exam on {t.exam.exam_date:%d %b %Y}")
               for t in user_tasks(db, user)]
    return Response(build_ics(events), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="studenthub-study-plan.ics"'})


@router.get("/stats", response_model=StatsOut)
def get_stats(today: date | None = Query(None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = resolve_today(today)
    tasks = user_tasks(db, user)
    by_exam = tasks_by_exam(tasks)
    done = [t for t in tasks if t.done]

    planned_per_day: dict[date, int] = defaultdict(int)
    done_per_day: dict[date, int] = defaultdict(int)
    for task in tasks:
        planned_per_day[task.day] += task.hours
        if task.done:
            done_per_day[task.day] += task.hours
    window = [today + timedelta(days=offset) for offset in range(-6, 8)]

    exams = []
    for exam in user_exams(db, user):
        if exam.exam_date < today:
            continue
        exam_done = sum(t.hours for t in by_exam[exam.id] if t.done)
        target = target_hours_for_exam(ExamInput(exam.id, exam.subject, exam.exam_date, exam.difficulty, exam.importance))
        exams.append({
            "exam_id": exam.id, "subject": exam.subject, "exam_date": exam.exam_date,
            "days_left": (exam.exam_date - today).days, "target_hours": target,
            "planned_hours": sum(t.hours for t in by_exam[exam.id]), "done_hours": exam_done,
            "readiness_percent": min(100, round(100 * exam_done / target)),
        })

    return {
        "today": today,
        "streak_days": study_streak({t.day for t in done}, today),
        "done_hours_total": sum(t.hours for t in done),
        "done_hours_last_7_days": sum(t.hours for t in done if today - timedelta(days=6) <= t.day <= today),
        "sessions_done": len(done),
        "sessions_missed": sum(1 for t in tasks if t.day < today and not t.done),
        "daily": [{"day": day, "planned_hours": planned_per_day[day], "done_hours": done_per_day[day]} for day in window],
        "exams": exams,
    }
