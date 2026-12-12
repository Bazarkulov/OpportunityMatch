"""To-do tasks: assignments, meetings, errands, housework... Dated tasks appear on the calendar."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Task, User, utcnow
from backend.routers.courses import find_course
from backend.schemas import TaskCreate, TaskDone, TaskOut, TaskUpdateBody

router = APIRouter(prefix="/api/tasks", tags=["to-do"])


def find_task(db: Session, user: User, task_id: str) -> Task:
    try:
        UUID(task_id)
    except ValueError:
        raise HTTPException(404, "Task not found")
    task = db.get(Task, task_id)
    if task is None or task.user_id != user.id:
        raise HTTPException(404, "Task not found")
    return task


def task_out(task: Task) -> dict:
    return {
        "id": task.id, "title": task.title, "category": task.category, "priority": task.priority,
        "due_date": task.due_date, "start_time": task.start_time, "end_time": task.end_time,
        "location": task.location, "notes": task.notes, "course_id": task.course_id,
        "course_name": task.course.name if task.course else None, "done": task.done,
    }


def apply_fields(db: Session, user: User, task: Task, body: TaskCreate) -> None:
    if body.course_id:
        find_course(db, user, body.course_id)
    for name in ("title", "category", "priority", "due_date", "start_time", "end_time", "location", "course_id"):
        setattr(task, name, getattr(body, name))
    task.notes = body.notes.strip() or None if body.notes else None


@router.get("", response_model=list[TaskOut])
def list_tasks(status: str = Query("all", pattern="^(all|open|done)$"),
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    priority = case({"high": 0, "normal": 1, "low": 2}, value=Task.priority)
    query = select(Task).where(Task.user_id == user.id)
    if status != "all":
        query = query.where(Task.done.is_(status == "done"))
    query = query.order_by(Task.done, Task.due_date.asc().nulls_last(), Task.start_time.asc().nulls_first(), priority, Task.created_at)
    return [task_out(task) for task in db.scalars(query)]


@router.post("", response_model=TaskOut, status_code=201)
def add_task(body: TaskCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = Task(user_id=user.id)
    apply_fields(db, user, task, body)
    db.add(task)
    db.commit()
    return task_out(task)


@router.put("/{task_id}", response_model=TaskOut)
def update_task(task_id: str, body: TaskUpdateBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = find_task(db, user, task_id)
    apply_fields(db, user, task, body)
    if task.done != body.done:
        task.done, task.done_at = body.done, utcnow() if body.done else None
    db.commit()
    return task_out(task)


@router.patch("/{task_id}/done", response_model=TaskOut)
def set_done(task_id: str, body: TaskDone, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = find_task(db, user, task_id)
    task.done, task.done_at = body.done, utcnow() if body.done else None
    db.commit()
    return task_out(task)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(find_task(db, user, task_id))
    db.commit()
