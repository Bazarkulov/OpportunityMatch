"""Turn raw listings into structured database rows.

Job-board postings are free text, so requirements are extracted with conservative rules: anything
that is not stated clearly stays NULL ("not published") instead of being guessed. Curated records
already have structured requirements and pass them in `RawOpportunity.structured`, which takes
precedence over text extraction.
"""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from bs4 import BeautifulSoup


@dataclass
class RawOpportunity:
    external_id: str
    title: str
    organization: str
    source: str
    source_url: str
    location: str | None
    content_html: str
    published_at: datetime | None = None
    metadata: dict[str, Any] | None = None
    structured: dict[str, Any] | None = None  # explicit values for Opportunity columns


# --- Vocabularies -------------------------------------------------------------------------------

DEGREES = {
    "bachelor": "Bachelor's", "undergraduate": "Bachelor's",
    "master": "Master's", "graduate student": "Master's",
    "doctoral": "Doctoral", "phd": "Doctoral",
}
FIELDS = [
    "Computer Science", "Data Science", "Engineering", "Robotics", "Economics", "Finance", "Design",
    "Public Policy", "Environmental Science", "Biology", "Chemistry", "Physics", "Mathematics",
]
SKILLS = [
    "Python", "JavaScript", "TypeScript", "React", "SQL", "C++", "Java", "Machine Learning", "Computer Vision",
    "ROS2", "Data Analysis", "Research", "Writing", "Figma", "Cloud Computing", "Git",
]
RELATED_FIELDS = "Related fields"
STRUCTURED_COLUMNS = {
    "opportunity_type", "remote", "deadline", "funding_status", "sample",
    "degree_requirements", "major_requirements", "nationality_restrictions", "excluded_nationalities",
    "minimum_gpa", "gpa_scale", "language_requirements",
    "required_skills", "preferred_skills", "fields", "keywords",
}

# --- Student filter -----------------------------------------------------------------------------

# The title decides. Descriptions of experienced roles often contain the same words
# ("industry internship experience", "fellow analysts", "new grads welcome").
STUDENT_TITLE = re.compile(
    r"\b(intern(ship)?s?|co-?op|student|undergrad(uate)?|graduate|new grad|fellow(ship)?|scholar(ship)?"
    r"|research assistant|trainee|apprentice(ship)?|ph\.?d|early career)\b", re.I)
NOT_STUDENT_TITLE = re.compile(r"\b(dean|recruiter|manager|director|senior|staff|principal)\b", re.I)
# A description only counts when it says the role itself is for enrolled students.
STUDENT_DESCRIPTION = re.compile(
    r"\b(this (?:internship|fellowship|co-?op|apprenticeship)|our (?:internship|fellowship|co-?op) program"
    r"|(?:currently|actively) (?:enrolled|pursuing)|must be (?:enrolled|pursuing)"
    r"|expected graduation|graduating (?:in|between|by))\b", re.I)


def is_student_opportunity(title: str, text: str) -> bool:
    title = title or ""
    if NOT_STUDENT_TITLE.search(title) and not re.search(r"\bintern", title, re.I):
        return False
    return bool(STUDENT_TITLE.search(title) or STUDENT_DESCRIPTION.search(text or ""))


# --- Text extraction ----------------------------------------------------------------------------

RELATED_FIELD_WORDING = re.compile(
    r"\b(or (?:(?:a|an|any|other|another|closely) )*(?:related|similar|equivalent)"
    r"|related (?:\w+ )?(?:fields?|disciplines?|areas?|majors?|degrees?))\b", re.I)
MAJOR_LINE = re.compile(r"\b(pursuing|degree in|major(?:ing)? in|students? in|enrolled in)\b", re.I)
SKILL_LINE = re.compile(r"\b(required|requirements?|proficien(?:t|cy)|experience (?:with|in)|knowledge of|familiar(?:ity)? with)\b", re.I)


def clean_html(value: str) -> str:
    soup = BeautifulSoup(html.unescape(value or ""), "html.parser")
    return "\n".join(line.strip() for line in soup.get_text("\n").splitlines() if line.strip())


def _mentions(text: str, candidates: list[str]) -> list[str]:
    lower = text.casefold()
    return [value for value in candidates if re.search(rf"(?<!\w){re.escape(value.casefold())}(?!\w)", lower)]


def _without_organization(values: list[str] | None, organization: str) -> list[str] | None:
    """Drop a 'skill' that is just the employer's own name (Figma's postings mention Figma)."""
    kept = [value for value in values or [] if value.casefold() != organization.strip().casefold()]
    return kept or None


def _degree_requirements(text: str) -> list[str] | None:
    lower = text.casefold()
    found = {canonical for phrase, canonical in DEGREES.items() if re.search(rf"\b{re.escape(phrase)}(?:'s)?\b", lower)}
    return sorted(found) or None


def _major_requirements(text: str) -> list[str] | None:
    lines = [line for line in text.splitlines() if MAJOR_LINE.search(line)]
    found = [field for line in lines for field in _mentions(line, FIELDS)]
    if found and any(RELATED_FIELD_WORDING.search(line) for line in lines):
        found.append(RELATED_FIELDS)
    return list(dict.fromkeys(found)) or None


def _required_skills(text: str) -> list[str] | None:
    lines = [line for line in text.splitlines() if SKILL_LINE.search(line)]
    found = [skill for line in lines for skill in _mentions(line, SKILLS)]
    return list(dict.fromkeys(found)) or None


def _minimum_gpa(text: str) -> tuple[float | None, float | None]:
    match = re.search(
        r"(?:minimum|min\.?|at least)\s+(?:cumulative\s+)?gpa(?:\s+of)?\s*[:≥>=-]?\s*(\d(?:\.\d+)?)"
        r"\s*(?:/|out of\s*)?(4(?:\.0)?|5(?:\.0)?|10(?:\.0)?)?", text, re.I)
    if not match:
        return None, None
    value = float(match.group(1))
    scale = float(match.group(2)) if match.group(2) else 4.0
    return (value, scale) if 0 <= value <= scale else (None, None)


def _deadline(text: str) -> date | None:
    patterns = (
        (r"(?:deadline|apply by|applications? close)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2})", "%Y-%m-%d"),
        (r"(?:deadline|apply by|applications? close)\s*[:\-]?\s*(\d{1,2}/\d{1,2}/\d{4})", "%m/%d/%Y"),
    )
    for pattern, date_format in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            try:
                return datetime.strptime(match.group(1), date_format).date()
            except ValueError:
                pass
    return None


def _opportunity_type(title: str, text: str) -> str | None:
    value = f"{title} {text[:500]}".casefold()
    for phrase, canonical in (
        ("research internship", "Research Internship"), ("intern", "Internship"), ("fellow", "Fellowship"),
        ("scholar", "Scholarship"), ("exchange", "Exchange Program"), ("research assistant", "Research"),
        ("co-op", "Co-op"), ("new grad", "Graduate Program"), ("early career", "Graduate Program"),
    ):
        if phrase in value:
            return canonical
    return None


# --- Main entry point ---------------------------------------------------------------------------

def normalize(raw: RawOpportunity) -> dict[str, Any]:
    """Return the column values for one Opportunity row."""
    text = clean_html(raw.content_html)
    combined = f"{raw.title}\n{text}"
    minimum_gpa, gpa_scale = _minimum_gpa(combined)
    location = raw.location.strip() if raw.location else None
    now = datetime.now(timezone.utc)

    values: dict[str, Any] = {
        "external_id": raw.external_id,
        "fingerprint": hashlib.sha256(f"{raw.organization}|{raw.title}|{location or ''}".casefold().encode()).hexdigest(),
        "title": raw.title.strip(),
        "organization": raw.organization.strip(),
        "description": text,
        "opportunity_type": _opportunity_type(raw.title, text),
        "source": raw.source,
        "source_url": raw.source_url,
        "sample": False,
        "location": location,
        "remote": True if re.search(r"\bremote\b", location or "", re.I) else (False if location else None),
        "deadline": _deadline(combined),
        "published_at": raw.published_at,
        "funding_status": "Paid" if re.search(r"\b(paid|salary|compensation|stipend)\b", combined, re.I) else None,
        "degree_requirements": _degree_requirements(combined),
        "major_requirements": _major_requirements(text),
        "nationality_restrictions": None,  # job boards rarely state this clearly; never guessed
        "excluded_nationalities": None,
        "minimum_gpa": minimum_gpa,
        "gpa_scale": gpa_scale,
        "language_requirements": None,
        "required_skills": _without_organization(_required_skills(text), raw.organization),
        "preferred_skills": None,
        "fields": _mentions(combined, FIELDS) or None,
        "keywords": _without_organization(_mentions(combined, SKILLS), raw.organization),
        "raw_source_text": text,
        "collected_at": now,
        "last_verified_at": now,
    }
    if raw.structured:
        unknown = set(raw.structured) - STRUCTURED_COLUMNS
        if unknown:
            raise ValueError(f"Unknown structured fields: {sorted(unknown)}")
        values.update(raw.structured)
    values["active"] = values["deadline"] is None or values["deadline"] >= now.date()
    return values
