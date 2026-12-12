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
    daily_hours: int | None  # the limit used by the last "generate", None in a GET
    exams: list[ExamOut]
    days: list[PlanDay]
    progress: PlanProgress
    outdated: bool  # an upcoming exam has no study sessions: generate the plan again


class PlanRequest(BaseModel):
    daily_hours: int = Field(6, ge=1, le=12)
    today: date | None = None  # the student's local date; defaults to the server's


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
