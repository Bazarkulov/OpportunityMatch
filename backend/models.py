"""Database tables (PostgreSQL).

Modules sharing the users table:
  Opportunities: student_profiles, opportunities, saved_opportunities, applications
  ExamSprint study planner: courses, exams, study_tasks, weekly_availability, days_off, study_settings
  Calendar & to-do: tasks (the calendar itself is read from all modules)

Requirement columns use NULL and [] with different meanings:
  NULL -> the listing did not publish this requirement (eligibility becomes "uncertain")
  []   -> the listing explicitly has no restriction
"""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from uuid import uuid4

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, Time, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid4())


def uuid_primary_key() -> Mapped[str]:
    return mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)


def timestamp(**kwargs) -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=utcnow, **kwargs)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = uuid_primary_key()
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = timestamp()

    profile: Mapped[StudentProfile | None] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint("gpa_scale IS NULL OR gpa_scale > 0", name="ck_profile_gpa_scale_positive"),
        CheckConstraint("gpa IS NULL OR (gpa >= 0 AND gpa_scale IS NOT NULL AND gpa <= gpa_scale)", name="ck_profile_gpa_within_scale"),
    )

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)

    degree_level: Mapped[str | None] = mapped_column(String(80))
    university: Mapped[str | None] = mapped_column(String(250))
    major: Mapped[str | None] = mapped_column(String(160))
    academic_year: Mapped[str | None] = mapped_column(String(80))
    nationality: Mapped[str | None] = mapped_column(String(100))
    gpa: Mapped[float | None] = mapped_column(Float)
    gpa_scale: Mapped[float | None] = mapped_column(Float)
    languages: Mapped[dict] = mapped_column(JSONB, default=dict)  # {"English": "Professional Fluency"}
    skills: Mapped[list] = mapped_column(JSONB, default=list)
    interests: Mapped[list] = mapped_column(JSONB, default=list)
    preferred_opportunity_types: Mapped[list] = mapped_column(JSONB, default=list)
    preferred_locations: Mapped[list] = mapped_column(JSONB, default=list)
    remote_preference: Mapped[bool | None] = mapped_column(Boolean)  # None = no preference
    extra_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = timestamp(onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="profile")


class Opportunity(Base):
    __tablename__ = "opportunities"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_opportunity_source_external"),
        CheckConstraint("minimum_gpa IS NULL OR minimum_gpa >= 0", name="ck_opportunity_minimum_gpa"),
        Index("ix_opportunities_active_deadline", "active", "deadline"),
    )

    id: Mapped[str] = uuid_primary_key()
    external_id: Mapped[str] = mapped_column(String(250))  # the id used by the source
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)  # sha256 of organization|title|location
    title: Mapped[str] = mapped_column(String(500))
    organization: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    opportunity_type: Mapped[str | None] = mapped_column(String(100))
    source: Mapped[str] = mapped_column(String(120), index=True)  # e.g. "greenhouse:figma", "curated"
    source_url: Mapped[str] = mapped_column(Text)
    sample: Mapped[bool] = mapped_column(Boolean, default=False)  # demonstration data, not a real listing
    location: Mapped[str | None] = mapped_column(String(300))
    remote: Mapped[bool | None] = mapped_column(Boolean)
    deadline: Mapped[date | None] = mapped_column(Date)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    discovered_at: Mapped[datetime] = timestamp()
    funding_status: Mapped[str | None] = mapped_column(String(200))

    # Eligibility requirements (see module docstring for NULL vs []).
    degree_requirements: Mapped[list | None] = mapped_column(JSONB)
    major_requirements: Mapped[list | None] = mapped_column(JSONB)
    nationality_restrictions: Mapped[list | None] = mapped_column(JSONB)  # nationalities that may apply
    excluded_nationalities: Mapped[list | None] = mapped_column(JSONB)  # nationalities that may not apply
    minimum_gpa: Mapped[float | None] = mapped_column(Float)
    gpa_scale: Mapped[float | None] = mapped_column(Float)
    language_requirements: Mapped[dict | None] = mapped_column(JSONB)

    # Matching signals.
    required_skills: Mapped[list | None] = mapped_column(JSONB)
    preferred_skills: Mapped[list | None] = mapped_column(JSONB)
    fields: Mapped[list | None] = mapped_column(JSONB)
    keywords: Mapped[list | None] = mapped_column(JSONB)

    raw_source_text: Mapped[str] = mapped_column(Text)  # kept so extraction can be audited
    collected_at: Mapped[datetime] = timestamp()
    last_verified_at: Mapped[datetime] = timestamp()
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class SavedOpportunity(Base):
    """Junction table for the many-to-many relation between users and opportunities."""
    __tablename__ = "saved_opportunities"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id", name="uq_saved_user_opportunity"),)

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[str] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = timestamp()

    opportunity: Mapped[Opportunity] = relationship()


class CollectionRun(Base):
    """Audit log of one `python -m backend.collect` run."""
    __tablename__ = "collection_runs"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'completed', 'partial', 'failed')", name="ck_collection_run_status"),
    )

    id: Mapped[str] = uuid_primary_key()
    started_at: Mapped[datetime] = timestamp()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), default="running")
    sources_succeeded: Mapped[int] = mapped_column(Integer, default=0)
    sources_failed: Mapped[int] = mapped_column(Integer, default=0)
    records_seen: Mapped[int] = mapped_column(Integer, default=0)
    records_upserted: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list] = mapped_column(JSONB, default=list)


# --- ExamSprint study planner -------------------------------------------------------------------

class Course(Base):
    """A course the student takes. Exams and to-do tasks (e.g. assignments) can belong to one."""
    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_course_user_name"),)

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str | None] = mapped_column(String(30))  # e.g. "ISE4133"
    instructor: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = timestamp()


class Exam(Base):
    """An exam the student is preparing for."""
    __tablename__ = "exams"
    __table_args__ = (
        CheckConstraint("difficulty BETWEEN 1 AND 5", name="ck_exam_difficulty"),
        CheckConstraint("importance BETWEEN 1 AND 5", name="ck_exam_importance"),
    )

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subject: Mapped[str] = mapped_column(String(120))
    exam_date: Mapped[date] = mapped_column(Date)
    difficulty: Mapped[int] = mapped_column(Integer)  # 1 = easy ... 5 = very hard
    importance: Mapped[int] = mapped_column(Integer, default=3, server_default="3")  # 1 = low ... 5 = critical
    # Added after the first release: see MIGRATIONS in backend/database.py. NULL = exam without a course.
    course_id: Mapped[str | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = timestamp()

    tasks: Mapped[list[StudyTask]] = relationship(back_populates="exam", cascade="all, delete-orphan", passive_deletes=True)
    course: Mapped[Course | None] = relationship()


class StudyTask(Base):
    """One planned study session: `hours` of one exam's subject on one day."""
    __tablename__ = "study_tasks"
    __table_args__ = (
        UniqueConstraint("exam_id", "day", name="uq_study_task_exam_day"),
        CheckConstraint("hours > 0", name="ck_study_task_hours_positive"),
        Index("ix_study_tasks_user_day", "user_id", "day"),
    )

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)
    hours: Mapped[int] = mapped_column(Integer)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = timestamp()

    exam: Mapped[Exam] = relationship(back_populates="tasks")


class WeeklyAvailability(Base):
    """How many hours the student can study on each weekday. A missing weekday means the default."""
    __tablename__ = "weekly_availability"
    __table_args__ = (
        UniqueConstraint("user_id", "weekday", name="uq_weekly_availability_user_weekday"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_weekly_availability_weekday"),  # 0 = Monday
        CheckConstraint("hours BETWEEN 0 AND 12", name="ck_weekly_availability_hours"),
    )

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    weekday: Mapped[int] = mapped_column(Integer)
    hours: Mapped[int] = mapped_column(Integer)


class DayOff(Base):
    """A date the student cannot study (no sessions are planned on it)."""
    __tablename__ = "days_off"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_day_off_user_day"),)

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)
    reason: Mapped[str | None] = mapped_column(String(120))


class StudySettings(Base):
    """Per-student planner state: a fingerprint of the inputs the current plan was generated from,
    so the app can tell when exams, availability or days off changed since then."""
    __tablename__ = "study_settings"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    plan_signature: Mapped[str | None] = mapped_column(String(64))
    plan_daily_hours: Mapped[int | None] = mapped_column(Integer)  # one limit for every day, if the plan used one
    plan_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    daily_limit: Mapped[int] = mapped_column(Integer, default=6, server_default="6")
    break_minutes: Mapped[int] = mapped_column(Integer, default=10, server_default="10")


# --- Opportunities: application tracker ----------------------------------------------------------

APPLICATION_STATUSES = ("planning", "applied", "interview", "offer", "rejected")


class Application(Base):
    """An application the student is working on: from a listing in the app, or added by hand."""
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "opportunity_id", name="uq_application_user_opportunity"),  # NULLs may repeat
        CheckConstraint("status IN ('planning', 'applied', 'interview', 'offer', 'rejected')", name="ck_application_status"),
    )

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[str | None] = mapped_column(ForeignKey("opportunities.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(500))
    organization: Mapped[str] = mapped_column(String(300))
    url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="planning")
    deadline: Mapped[date | None] = mapped_column(Date)
    applied_on: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = timestamp()
    updated_at: Mapped[datetime] = timestamp(onupdate=utcnow)


# --- Calendar & to-do ----------------------------------------------------------------------------

TASK_CATEGORIES = ("assignment", "meeting", "errand", "housework", "personal", "other")
TASK_PRIORITIES = ("low", "normal", "high")


class Task(Base):
    """A to-do item: an assignment, a meeting, housework, going somewhere... With a date it shows on the
    calendar; with a start time it is placed in the day's timeline."""
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("category IN ('assignment', 'meeting', 'errand', 'housework', 'personal', 'other')", name="ck_task_category"),
        CheckConstraint("priority IN ('low', 'normal', 'high')", name="ck_task_priority"),
        CheckConstraint("end_time IS NULL OR (start_time IS NOT NULL AND end_time > start_time)", name="ck_task_time_order"),
        CheckConstraint("start_time IS NULL OR due_date IS NOT NULL", name="ck_task_time_needs_date"),
        Index("ix_tasks_user_due_date", "user_id", "due_date"),
    )

    id: Mapped[str] = uuid_primary_key()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(20), default="other")
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    due_date: Mapped[date | None] = mapped_column(Date)  # NULL = some day, no date yet
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    location: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)
    course_id: Mapped[str | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = timestamp()

    course: Mapped[Course | None] = relationship()
