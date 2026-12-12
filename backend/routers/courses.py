"""Courses: a simple list (name, optional code and instructor) that exams and to-do tasks can use."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Course, Exam, Task, User
from backend.schemas import CourseCreate, CourseOut

router = APIRouter(prefix="/api/courses", tags=["courses"])


def find_course(db: Session, user: User, course_id: str) -> Course:
    try:
        UUID(course_id)
    except ValueError:
        raise HTTPException(404, "Course not found")
    course = db.get(Course, course_id)
    if course is None or course.user_id != user.id:
        raise HTTPException(404, "Course not found")
    return course


def course_named(db: Session, user: User, name: str) -> Course | None:
    return db.scalar(select(Course).where(Course.user_id == user.id, func.lower(Course.name) == name.lower()))


def get_or_create_course(db: Session, user: User, name: str) -> Course:
    """The student's course with this name (any letter case), created if it does not exist yet."""
    course = course_named(db, user, name)
    if course is None:
        course = Course(user_id=user.id, name=name)
        db.add(course)
        db.flush()
    return course


def course_out(db: Session, course: Course) -> dict:
    return {
        "id": course.id, "name": course.name, "code": course.code, "instructor": course.instructor,
        "exam_count": db.scalar(select(func.count(Exam.id)).where(Exam.course_id == course.id)),
        "open_task_count": db.scalar(select(func.count(Task.id)).where(Task.course_id == course.id, Task.done.is_(False))),
    }


@router.get("", response_model=list[CourseOut])
def list_courses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    courses = db.scalars(select(Course).where(Course.user_id == user.id).order_by(func.lower(Course.name)))
    return [course_out(db, course) for course in courses]


@router.post("", response_model=CourseOut, status_code=201)
def add_course(body: CourseCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if course_named(db, user, body.name):
        raise HTTPException(409, "You already have a course with this name")
    course = Course(user_id=user.id, name=body.name, code=body.code, instructor=body.instructor)
    db.add(course)
    db.commit()
    return course_out(db, course)


@router.put("/{course_id}", response_model=CourseOut)
def update_course(course_id: str, body: CourseCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = find_course(db, user, course_id)
    other = course_named(db, user, body.name)
    if other is not None and other.id != course.id:
        raise HTTPException(409, "You already have a course with this name")
    course.name, course.code, course.instructor = body.name, body.code, body.instructor
    # Exams keep the course name as their subject, so the planner and calendar show the new name.
    db.execute(update(Exam).where(Exam.course_id == course.id).values(subject=body.name))
    db.commit()
    return course_out(db, course)


@router.delete("/{course_id}", status_code=204)
def delete_course(course_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Exams and tasks of the course stay; they just no longer belong to a course."""
    db.delete(find_course(db, user, course_id))
    db.commit()
