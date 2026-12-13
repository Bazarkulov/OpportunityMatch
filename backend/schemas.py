"""API request and response shapes (validated by Pydantic)."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


# --- Authentication -----------------------------------------------------------------------------

class AuthRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class UserOut(BaseModel):
    id: str
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Student profile ----------------------------------------------------------------------------

class ProfileBase(BaseModel):
    degree_level: str | None = None
    university: str | None = None
    major: str | None = None
    academic_year: str | None = None
    nationality: str | None = None
    gpa: float | None = Field(default=None, ge=0)
    gpa_scale: float | None = Field(default=None, gt=0)
    languages: dict[str, str] = Field(default_factory=dict)
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    preferred_opportunity_types: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    remote_preference: bool | None = None
    extra_data: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def gpa_fits_scale(self):
        if self.gpa is not None and self.gpa_scale is None:
            raise ValueError("gpa_scale is required when gpa is provided")
        if self.gpa is not None and self.gpa_scale is not None and self.gpa > self.gpa_scale:
            raise ValueError("gpa cannot exceed gpa_scale")
        return self


class ProfileUpdate(ProfileBase):
    pass


class ProfileOut(ProfileBase):
    id: str
    user_id: str
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# --- Opportunities and recommendations ----------------------------------------------------------

class OpportunityOut(BaseModel):
    id: str
    external_id: str
    title: str
    organization: str
    description: str
    opportunity_type: str | None
    source: str
    source_url: str
    sample: bool
    location: str | None
    remote: bool | None
    deadline: date | None
    published_at: datetime | None
    discovered_at: datetime
    funding_status: str | None
    degree_requirements: list[str] | None
    major_requirements: list[str] | None
    nationality_restrictions: list[str] | None
    excluded_nationalities: list[str] | None
    minimum_gpa: float | None
    gpa_scale: float | None
    language_requirements: dict[str, str] | None
    required_skills: list[str] | None
    preferred_skills: list[str] | None
    fields: list[str] | None
    keywords: list[str] | None
    collected_at: datetime
    last_verified_at: datetime
    active: bool
    saved: bool = False
    model_config = ConfigDict(from_attributes=True)


EligibilityStatus = Literal["eligible", "ineligible", "uncertain"]


class EligibilityResult(BaseModel):
    status: EligibilityStatus
    passed: list[str]
    failed: list[str]
    unknown: list[str]


class MatchComponent(BaseModel):
    name: str
    score: float
    weight: float
    explanation: str


class MatchResult(BaseModel):
    overall_score: float
    components: list[MatchComponent]
    matched_characteristics: list[str]
    missing_preferred_characteristics: list[str]
    explanation: str


class RecommendationOut(BaseModel):
    opportunity: OpportunityOut
    eligibility: EligibilityResult
    match: MatchResult


# --- Dashboard ----------------------------------------------------------------------------------

class ProfileCompleteness(BaseModel):
    has_profile: bool
    percent: int
    missing: list[str]
    missing_for_eligibility: list[str]


class DashboardCounts(BaseModel):
    eligible: int
    uncertain: int
    ineligible: int
    saved: int
    closing_soon: int


class DashboardOut(BaseModel):
    profile: ProfileCompleteness
    counts: DashboardCounts
    closing_soon_days: int
    closing_soon: list[RecommendationOut]
    top_matches: list[RecommendationOut]


# --- ExamSprint study planner -------------------------------------------------------------------

def clean_text(value: str | None) -> str | None:
    """Collapse whitespace; empty text becomes None."""
    if value is None:
        return None
    value = " ".join(value.split())
    return value or None


class CourseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str | None = Field(None, max_length=30)
    instructor: str | None = Field(None, max_length=120)

    @model_validator(mode="after")
    def clean(self) -> "CourseCreate":
        self.name, self.code, self.instructor = clean_text(self.name), clean_text(self.code), clean_text(self.instructor)
        if not self.name:
            raise ValueError("Course name must not be empty")
        return self


class CourseOut(BaseModel):
    id: str
    name: str
    code: str | None
    instructor: str | None
    exam_count: int
    open_task_count: int


class ExamCreate(BaseModel):
    """An exam for an existing course (`course_id`), a new course (`new_course`), or just a `subject`."""
    subject: str | None = Field(None, max_length=120)
    course_id: str | None = None
    new_course: str | None = Field(None, max_length=120)
    exam_date: date
    difficulty: int = Field(ge=1, le=5)
    importance: int = Field(default=3, ge=1, le=5)

    @model_validator(mode="after")
    def one_subject(self) -> "ExamCreate":
        self.subject, self.new_course = clean_text(self.subject), clean_text(self.new_course)
        if sum(x is not None for x in (self.subject, self.course_id, self.new_course)) != 1:
            raise ValueError("Choose a course, add a new course, or enter a subject")
        return self


class ExamUpdate(BaseModel):
    """Change an exam; fields that are left out stay as they are."""
    subject: str | None = Field(None, min_length=1, max_length=120)
    course_id: str | None = None
    new_course: str | None = Field(None, max_length=120)
    exam_date: date | None = None
    difficulty: int | None = Field(None, ge=1, le=5)
    importance: int | None = Field(None, ge=1, le=5)

    @model_validator(mode="after")
    def clean_subject(self) -> "ExamUpdate":
        if self.subject is not None:
            self.subject = " ".join(self.subject.split())
            if not self.subject:
                raise ValueError("Subject must not be empty")
        return self


class ExamOut(BaseModel):
    id: str
    subject: str
    course_id: str | None
    exam_date: date
    difficulty: int
    importance: int
    days_left: int
    target_hours: int
    planned_hours: int  # done + not yet done
    done_hours: int
    unscheduled_hours: int  # target hours not in the plan (too little time, or plan not generated yet)


class StudyTaskOut(BaseModel):
    id: str
    exam_id: str
    subject: str
    day: date
    hours: int
    done: bool
    missed: bool  # the day has passed and it was not marked done


class PlanDay(BaseModel):
    day: date
    total_hours: int
    break_minutes: int
    tasks: list[StudyTaskOut]


class PlanProgress(BaseModel):
    done_hours: int
    total_hours: int
    percent: int


class PlanOut(BaseModel):
    today: date
    exams: list[ExamOut]
    days: list[PlanDay]
    days_off: list[date]
    progress: PlanProgress
    generated: bool  # a plan has been generated at least once
    outdated: bool  # exams, availability or days off changed since the plan was generated
    daily_limit: int
    break_minutes: int
    recommendations: list[str]


class PlanRequest(BaseModel):
    # One limit for every day. Left out: the student's weekly availability is used.
    daily_hours: int | None = Field(None, ge=1, le=12)
    today: date | None = None  # the student's local date; defaults to the server's


class AvailabilityUpdate(BaseModel):
    weekday_hours: list[int] = Field(min_length=7, max_length=7)  # Monday first, 0-12 each
    daily_limit: int = Field(default=6, ge=1, le=12)
    break_minutes: int = Field(default=10, ge=0, le=60)

    @model_validator(mode="after")
    def hours_in_range(self) -> "AvailabilityUpdate":
        if not all(0 <= hours <= 12 for hours in self.weekday_hours):
            raise ValueError("Hours per day must be between 0 and 12")
        if sum(self.weekday_hours) == 0:
            raise ValueError("Allow at least one hour in the week")
        return self


class DayOffCreate(BaseModel):
    day: date
    reason: str | None = Field(None, max_length=120)


class DayOffOut(BaseModel):
    id: str
    day: date
    reason: str | None


class AvailabilityOut(BaseModel):
    weekday_hours: list[int]
    days_off: list[DayOffOut]
    daily_limit: int
    break_minutes: int


class StatsDay(BaseModel):
    day: date
    planned_hours: int
    done_hours: int


class ExamReadiness(BaseModel):
    exam_id: str
    subject: str
    exam_date: date
    days_left: int
    target_hours: int
    planned_hours: int
    done_hours: int
    readiness_percent: int  # done hours / hours the exam needs


class StatsOut(BaseModel):
    today: date
    streak_days: int
    done_hours_total: int
    done_hours_last_7_days: int
    sessions_done: int
    sessions_missed: int
    daily: list[StatsDay]  # the past 7 days and the next 7 days
    exams: list[ExamReadiness]


class TaskUpdate(BaseModel):
    done: bool


# --- Application tracker ------------------------------------------------------------------------

ApplicationStatus = Literal["planning", "applied", "interview", "offer", "rejected"]


class ApplicationCreate(BaseModel):
    """Track a listing from the app (`opportunity_id`), or add one by hand (`title` + `organization`)."""
    opportunity_id: str | None = None
    title: str | None = Field(None, max_length=500)
    organization: str | None = Field(None, max_length=300)
    url: str | None = Field(None, max_length=2000)
    deadline: date | None = None
    status: ApplicationStatus = "planning"
    notes: str | None = Field(None, max_length=5000)

    @model_validator(mode="after")
    def listing_or_manual(self) -> "ApplicationCreate":
        self.title, self.organization, self.url = clean_text(self.title), clean_text(self.organization), clean_text(self.url)
        if self.opportunity_id is None and not (self.title and self.organization):
            raise ValueError("Enter the position and the organization")
        if self.url and not self.url.startswith(("http://", "https://")):
            raise ValueError("The link must start with http:// or https://")
        return self


class ApplicationUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=500)
    organization: str | None = Field(None, min_length=1, max_length=300)
    url: str | None = Field(None, max_length=2000)
    status: ApplicationStatus | None = None
    deadline: date | None = None
    applied_on: date | None = None
    notes: str | None = Field(None, max_length=5000)

    @model_validator(mode="after")
    def check_url(self) -> "ApplicationUpdate":
        if self.url and not self.url.strip().startswith(("http://", "https://")):
            raise ValueError("The link must start with http:// or https://")
        return self


class ApplicationOut(BaseModel):
    id: str
    opportunity_id: str | None
    title: str
    organization: str
    url: str | None
    status: ApplicationStatus
    deadline: date | None
    applied_on: date | None
    notes: str | None
    sample: bool  # the linked listing is demonstration data
    updated_at: datetime


# --- To-do tasks -------------------------------------------------------------------------------

TaskCategory = Literal["assignment", "meeting", "errand", "housework", "personal", "other"]
TaskPriority = Literal["low", "normal", "high"]


class TaskBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: TaskCategory = "other"
    priority: TaskPriority = "normal"
    due_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    location: str | None = Field(None, max_length=200)
    notes: str | None = Field(None, max_length=5000)
    course_id: str | None = None

    @model_validator(mode="after")
    def check(self) -> "TaskBase":
        self.title, self.location = clean_text(self.title), clean_text(self.location)
        if not self.title:
            raise ValueError("Title must not be empty")
        if self.start_time and not self.due_date:
            raise ValueError("A task with a time needs a date")
        if self.end_time and not self.start_time:
            raise ValueError("Add a start time before an end time")
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("The end time must be after the start time")
        return self


class TaskCreate(TaskBase):
    pass


class TaskUpdateBody(TaskBase):
    """Full replacement of a task's fields, plus `done`."""
    done: bool = False


class TaskDone(BaseModel):
    done: bool


class TaskOut(BaseModel):
    id: str
    title: str
    category: TaskCategory
    priority: TaskPriority
    due_date: date | None
    start_time: time | None
    end_time: time | None
    location: str | None
    notes: str | None
    course_id: str | None
    course_name: str | None
    done: bool


# --- Calendar ----------------------------------------------------------------------------------

CalendarKind = Literal["exam", "study", "task", "application", "deadline", "day_off"]


class CalendarItem(BaseModel):
    """One thing on the calendar, from any module."""
    id: str  # "<kind>-<row id>"
    kind: CalendarKind
    category: str | None  # task category, or application status
    title: str
    subtitle: str | None
    day: date
    start_time: time | None
    end_time: time | None
    done: bool
    link: str  # page of the website that manages this item


# --- Collection ---------------------------------------------------------------------------------

class CollectionResult(BaseModel):
    run_id: str
    status: str
    sources_succeeded: int
    sources_failed: int
    records_seen: int
    records_upserted: int
    errors: list[str]
