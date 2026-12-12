"""ExamSprint study planner: add exams, generate a study plan, tick off sessions."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Exam, StudyTask, User, utcnow
from backend.planner import ExamInput, StudySession, build_plan, target_hours
from backend.schemas import ExamCreate, ExamOut, PlanOut, PlanRequest, TaskUpdate

router = APIRouter(prefix="/api/planner", tags=["study planner"])

MAX_DAYS_AHEAD = 365


def resolve_today(value: date | None) -> date:
    """The student's local date. The server may run in another time zone (Render uses UTC),
    so the browser sends its own date; it may differ from the server's by at most one day."""
    server_today = date.today()
    if value is None:
        return server_today
    if abs((value - server_today).days) > 1:
        raise HTTPException(422, "today must be within one day of the server date")
    return value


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


def exam_out(exam: Exam, tasks: list[StudyTask], today: date) -> dict:
    planned = sum(t.hours for t in tasks)
    done = sum(t.hours for t in tasks if t.done)
    upcoming = exam.exam_date > today
    return {
        "id": exam.id, "subject": exam.subject, "exam_date": exam.exam_date, "difficulty": exam.difficulty,
        "days_left": (exam.exam_date - today).days,
        "target_hours": target_hours(exam.difficulty),
        "planned_hours": planned, "done_hours": done,
        "unscheduled_hours": max(0, target_hours(exam.difficulty) - planned) if upcoming else 0,
    }


def plan_out(db: Session, user: User, today: date, daily_hours: int | None = None) -> dict:
    exams = user_exams(db, user)
    tasks = user_tasks(db, user)
    by_exam: dict[str, list[StudyTask]] = defaultdict(list)
    for task in tasks:
        by_exam[task.exam_id].append(task)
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
            "tasks": [{"id": t.id, "exam_id": t.exam_id, "subject": t.exam.subject, "day": t.day, "hours": t.hours,
                       "done": t.done, "missed": t.day < today and not t.done} for t in day_tasks],
        })

    total = sum(t.hours for t in tasks)
    done = sum(t.hours for t in tasks if t.done)
    return {
        "today": today,
        "daily_hours": daily_hours,
        "exams": [exam_out(exam, by_exam[exam.id], today) for exam in exams],
        "days": days,
        "progress": {"done_hours": done, "total_hours": total, "percent": round(100 * done / total) if total else 0},
        "outdated": any(exam.exam_date > today and not by_exam[exam.id] for exam in exams),
    }


@router.get("/exams", response_model=list[ExamOut])
def list_exams(today: date | None = Query(None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return plan_out(db, user, resolve_today(today))["exams"]


@router.post("/exams", response_model=ExamOut, status_code=201)
def add_exam(body: ExamCreate, today: date | None = Query(None),
             user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = resolve_today(today)
    if body.exam_date < today:
        raise HTTPException(422, "The exam date has already passed")
    if body.exam_date > today + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(422, "The exam date must be within one year")
    exam = Exam(user_id=user.id, subject=body.subject, exam_date=body.exam_date, difficulty=body.difficulty)
    db.add(exam)
    db.commit()
    return exam_out(exam, [], today)


@router.delete("/exams/{exam_id}", status_code=204)
def delete_exam(exam_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(find_owned(db, Exam, exam_id, user, "Exam"))
    db.commit()


@router.get("/plan", response_model=PlanOut)
def get_plan(today: date | None = Query(None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return plan_out(db, user, resolve_today(today))


@router.post("/plan", response_model=PlanOut)
def generate_plan(body: PlanRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Replace every session that is not done yet with a fresh plan. Done sessions are kept and
    count towards each exam's hours; missed sessions are dropped and their hours planned again."""
    today = resolve_today(body.today)
    exams = user_exams(db, user)
    done = [t for t in user_tasks(db, user) if t.done]
    plan = build_plan(
        [ExamInput(e.id, e.subject, e.exam_date, e.difficulty) for e in exams], today, body.daily_hours,
        [StudySession(t.exam_id, t.day, t.hours) for t in done],
    )
    db.execute(delete(StudyTask).where(StudyTask.user_id == user.id, StudyTask.done.is_(False)))
    db.add_all(StudyTask(user_id=user.id, exam_id=s.exam_id, day=s.day, hours=s.hours) for s in plan.sessions)
    db.commit()
    db.expire_all()
    return plan_out(db, user, today, body.daily_hours)


@router.patch("/tasks/{task_id}", response_model=PlanOut)
def update_task(task_id: str, body: TaskUpdate, today: date | None = Query(None),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Mark a study session done or not done; answers with the updated plan and progress."""
    task = find_owned(db, StudyTask, task_id, user, "Study session")
    task.done = body.done
    task.done_at = utcnow() if body.done else None
    db.commit()
    return plan_out(db, user, resolve_today(today))
