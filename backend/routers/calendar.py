"""The combined calendar: exams, study sessions, to-do tasks, application deadlines, deadlines of saved
listings and days off, read from every module for a date range."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.ical import CalendarEvent, build_ics
from backend.models import Application, DayOff, Exam, Opportunity, SavedOpportunity, StudyTask, Task, User
from backend.schemas import CalendarItem

router = APIRouter(prefix="/api/calendar", tags=["calendar"])

MAX_RANGE_DAYS = 100
KIND_ORDER = {"day_off": 0, "exam": 1, "application": 2, "deadline": 3, "task": 4, "study": 5}
CATEGORY_LABELS = {"assignment": "Assignment", "meeting": "Meeting", "errand": "Errand", "housework": "Housework",
                   "personal": "Personal", "other": "Task"}


def calendar_items(db: Session, user: User, start: date, end: date) -> list[dict]:
    items: list[dict] = []

    def add(kind, row_id, title, day, *, category=None, subtitle=None, start_time=None, end_time=None, done=False, link):
        items.append({"id": f"{kind}-{row_id}", "kind": kind, "category": category, "title": title, "subtitle": subtitle,
                      "day": day, "start_time": start_time, "end_time": end_time, "done": done, "link": link})

    for exam in db.scalars(select(Exam).where(Exam.user_id == user.id, Exam.exam_date.between(start, end))):
        add("exam", exam.id, exam.subject, exam.exam_date, subtitle=f"Exam · difficulty {exam.difficulty}/5", link="/planner/exams")

    for session in db.scalars(select(StudyTask).where(StudyTask.user_id == user.id, StudyTask.day.between(start, end))):
        add("study", session.id, session.exam.subject, session.day, subtitle=f"Study {session.hours} h",
            done=session.done, link="/planner")

    for task in db.scalars(select(Task).where(Task.user_id == user.id, Task.due_date.between(start, end))):
        details = [CATEGORY_LABELS[task.category]] + [x for x in (task.course.name if task.course else None, task.location) if x]
        add("task", task.id, task.title, task.due_date, category=task.category, subtitle=" · ".join(details),
            start_time=task.start_time, end_time=task.end_time, done=task.done, link="/todo")

    tracked = set()
    for application in db.scalars(select(Application).where(Application.user_id == user.id)):
        if application.opportunity_id:
            tracked.add(application.opportunity_id)
        if application.deadline and start <= application.deadline <= end:
            add("application", application.id, application.title, application.deadline, category=application.status,
                subtitle=f"Application deadline · {application.organization}",
                done=application.status != "planning", link="/applications")

    saved = db.scalars(select(Opportunity).join(SavedOpportunity)
                       .where(SavedOpportunity.user_id == user.id, Opportunity.deadline.between(start, end)))
    for opportunity in saved:
        if opportunity.id not in tracked:
            add("deadline", opportunity.id, opportunity.title, opportunity.deadline,
                subtitle=f"Saved listing closes · {opportunity.organization}", link=f"/opportunity/?id={opportunity.id}")

    for day_off in db.scalars(select(DayOff).where(DayOff.user_id == user.id, DayOff.day.between(start, end))):
        add("day_off", day_off.id, day_off.reason or "Day off", day_off.day, subtitle="Day off", link="/planner/availability")

    items.sort(key=lambda i: (i["day"], i["start_time"] is not None, i["start_time"] or "", KIND_ORDER[i["kind"]], i["title"].lower()))
    return items


@router.get("", response_model=list[CalendarItem])
def get_calendar(start: date, end: date, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if end < start:
        raise HTTPException(422, "end must not be before start")
    if (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(422, f"The range can be at most {MAX_RANGE_DAYS} days")
    return calendar_items(db, user, start, end)


@router.get("/export.ics")
def export_calendar(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everything from 30 days ago to a year ahead, as an .ics file."""
    today = date.today()
    events = []
    for item in calendar_items(db, user, today - timedelta(days=30), today + timedelta(days=365)):
        if item["kind"] == "day_off":
            continue
        prefix = {"exam": "Exam: ", "study": "Study: ", "application": "Deadline: ", "deadline": "Closes: "}.get(item["kind"], "")
        events.append(CalendarEvent(item["id"], item["day"], prefix + item["title"], item["subtitle"] or "",
                                    item["start_time"], item["end_time"]))
    return Response(build_ics(events), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="studenthub-calendar.ics"'})
