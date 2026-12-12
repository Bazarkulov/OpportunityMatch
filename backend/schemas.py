"""API request and response shapes (validated by Pydantic)."""
from __future__ import annotations

from datetime import date, datetime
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

class ExamCreate(BaseModel):
    subject: str = Field(min_length=1, max_length=120)
    exam_date: date
    difficulty: int = Field(ge=1, le=5)

    @model_validator(mode="after")
    def clean_subject(self) -> "ExamCreate":
        self.subject = " ".join(self.subject.split())
        if not self.subject:
            raise ValueError("Subject must not be empty")
        return self


class ExamUpdate(BaseModel):
    """Change an exam; fields that are left out stay as they are."""
    subject: str | None = Field(None, min_length=1, max_length=120)
    exam_date: date | None = None
    difficulty: int | None = Field(None, ge=1, le=5)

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
    exam_date: date
    difficulty: int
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


class PlanRequest(BaseModel):
    # One limit for every day. Left out: the student's weekly availability is used.
    daily_hours: int | None = Field(None, ge=1, le=12)
    today: date | None = None  # the student's local date; defaults to the server's


class AvailabilityUpdate(BaseModel):
    weekday_hours: list[int] = Field(min_length=7, max_length=7)  # Monday first, 0-12 each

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


# --- Collection ---------------------------------------------------------------------------------

class CollectionResult(BaseModel):
    run_id: str
    status: str
    sources_succeeded: int
    sources_failed: int
    records_seen: int
    records_upserted: int
    errors: list[str]
