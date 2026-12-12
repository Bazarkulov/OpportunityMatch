"""Step 1 of matching: can this student apply? (rule-based, independent of the relevance score)

Each rule returns pass, fail or unknown:
  * any fail            -> "ineligible"
  * otherwise any unknown -> "uncertain"   (missing information never counts against the student)
  * otherwise           -> "eligible"
"""
from __future__ import annotations

import re
from typing import Any

from backend.normalization import FIELDS, RELATED_FIELDS

PROFICIENCY_LEVELS = {"none required": 0, "basic": 1, "conversational": 2, "professional fluency": 3, "native": 4}

# Profiles are typed by people, so "Bachelor", "bachelors", "BS" and "B.Sc." must mean the same thing.
DEGREE_CODES = {
    "bs": "Bachelor's", "bsc": "Bachelor's", "ba": "Bachelor's", "beng": "Bachelor's",
    "ms": "Master's", "msc": "Master's", "ma": "Master's", "meng": "Master's", "mba": "Master's",
    "phd": "Doctoral", "dphil": "Doctoral",
}
MAJOR_ALIASES = {
    "cs": "Computer Science", "comp sci": "Computer Science", "computer sciences": "Computer Science",
    "computer science and engineering": "Computer Science", "software engineering": "Computer Science",
    "ds": "Data Science", "data analytics": "Data Science",
    "math": "Mathematics", "maths": "Mathematics", "applied mathematics": "Mathematics",
    "econ": "Economics", "economy": "Economics",
}
COUNTRY_ALIASES = {
    "korea": "south korea", "republic of korea": "south korea", "korean": "south korea", "south korean": "south korea",
    "usa": "united states", "us": "united states", "united states of america": "united states", "american": "united states",
    "uk": "united kingdom", "great britain": "united kingdom", "british": "united kingdom",
    "kazakhstani": "kazakhstan", "kazakh": "kazakhstan", "uzbek": "uzbekistan", "kyrgyz": "kyrgyzstan",
    "chinese": "china", "japanese": "japan", "indian": "india", "german": "germany", "vietnamese": "vietnam",
}


# --- Small helpers ------------------------------------------------------------------------------

def _get(value: Any, name: str) -> Any:
    """Read a field from an ORM object or a plain dict (tests use dicts)."""
    return value.get(name) if isinstance(value, dict) else getattr(value, name, None)


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


def _no_restriction(values: list[str]) -> bool:
    return not values or any(_norm(x) == "any" for x in values)


def canonical_degree(value: str | None) -> str | None:
    """Map a free-text degree to Bachelor's / Master's / Doctoral, or None when unrecognized."""
    letters = re.sub(r"[^a-z]", "", (value or "").casefold())
    if not letters:
        return None
    if "bachelor" in letters or "undergrad" in letters:
        return "Bachelor's"
    if "master" in letters:
        return "Master's"
    if "doctor" in letters or "phd" in letters:
        return "Doctoral"
    return DEGREE_CODES.get(letters.removesuffix("degree"))


def canonical_major(value: str | None) -> str | None:
    """Map a free-text major to one of FIELDS, or None when unrecognized."""
    normalized = _norm(value or "")
    if normalized in MAJOR_ALIASES:
        return MAJOR_ALIASES[normalized]
    return next((field for field in FIELDS if field.casefold() == normalized), None)


def canonical_country(value: str) -> str:
    normalized = _norm(value)
    return COUNTRY_ALIASES.get(normalized, normalized)


class _Result:
    def __init__(self) -> None:
        self.passed: list[str] = []
        self.failed: list[str] = []
        self.unknown: list[str] = []

    def check(self, ok: bool, success: str, failure: str) -> None:
        (self.passed if ok else self.failed).append(success if ok else failure)


# --- The five rules -----------------------------------------------------------------------------

def _check_degree(student: Any, opportunity: Any, result: _Result) -> None:
    degree, required = _get(student, "degree_level"), _get(opportunity, "degree_requirements")
    if required is None:
        result.unknown.append("Degree requirements were not published.")
    elif _no_restriction(required):
        result.passed.append("No degree restriction was published.")
    elif not degree:
        result.unknown.append("Your degree level is missing from your profile.")
    elif canonical_degree(degree) is None:
        result.unknown.append(f"Degree level '{degree}' could not be compared with {required}.")
    else:
        accepted = {canonical_degree(x) or _norm(x) for x in required}
        result.check(canonical_degree(degree) in accepted,
                     f"Degree level {degree} is accepted.", f"Degree level {degree} is not among {required}.")


def _major_matches(major: str, required: set[str]) -> bool:
    canonical = canonical_major(major)
    if canonical and canonical.casefold() in required:
        return True
    # "Mechanical Engineering" satisfies a broad "Engineering" requirement.
    return "engineering" in required and "engineering" in major.casefold()


def _check_major(student: Any, opportunity: Any, result: _Result) -> None:
    major, required = _get(student, "major"), _get(opportunity, "major_requirements")
    if required is None:
        result.unknown.append("Major or field requirements were not published.")
        return
    if _no_restriction(required):
        result.passed.append("No major restriction was published.")
        return
    if not major:
        result.unknown.append("Your major is missing from your profile.")
        return
    named = [x for x in required if x != RELATED_FIELDS]
    if _major_matches(major, {_norm(x) for x in named}):
        result.passed.append(f"Major {major} is accepted.")
    elif RELATED_FIELDS in required:
        result.unknown.append(f"Major {major} is not listed in {named}, but the listing also accepts related fields.")
    elif canonical_major(major) is None:
        result.unknown.append(f"Major '{major}' could not be compared with {named}.")
    else:
        result.failed.append(f"Major {major} is not among {named}.")


def _check_nationality(student: Any, opportunity: Any, result: _Result) -> None:
    nationality = _get(student, "nationality")
    allowed, excluded = _get(opportunity, "nationality_restrictions"), _get(opportunity, "excluded_nationalities")
    if allowed is None and excluded is None:
        result.unknown.append("Nationality eligibility was not published.")
        return
    if allowed is not None and _no_restriction(allowed) and not excluded:
        result.passed.append("No nationality restriction was published.")
        return
    if not nationality:
        result.unknown.append("Your nationality is missing from your profile.")
        return
    country = canonical_country(nationality)
    if excluded and country in {canonical_country(x) for x in excluded}:
        result.failed.append(f"Applicants from {nationality} are not eligible.")
    elif allowed and not _no_restriction(allowed) and country not in {canonical_country(x) for x in allowed}:
        result.failed.append(f"Nationality {nationality} is not among {allowed}.")
    else:
        result.passed.append(f"Nationality {nationality} is accepted.")


def _check_gpa(student: Any, opportunity: Any, result: _Result) -> None:
    minimum = _get(opportunity, "minimum_gpa")
    gpa, scale = _get(student, "gpa"), _get(student, "gpa_scale")
    if minimum is None:
        result.unknown.append("Minimum GPA was not published.")
    elif gpa is None or scale is None:
        result.unknown.append("Your GPA or GPA scale is missing from your profile.")
    else:
        # Compare percentages so a 4.5 scale and a 4.0 scale can be compared fairly.
        normalized, threshold = gpa / scale, minimum / (_get(opportunity, "gpa_scale") or 4.0)
        result.check(normalized >= threshold,
                     f"Normalized GPA {normalized:.1%} meets the {threshold:.1%} minimum.",
                     f"Normalized GPA {normalized:.1%} is below the {threshold:.1%} minimum.")


def _check_languages(student: Any, opportunity: Any, result: _Result) -> None:
    required = _get(opportunity, "language_requirements")
    if required is None:
        result.unknown.append("Language requirements were not published.")
        return
    if not required:
        result.passed.append("No language restriction was published.")
        return
    spoken = {_norm(name): level for name, level in (_get(student, "languages") or {}).items()}
    for language, level_needed in required.items():
        needed = PROFICIENCY_LEVELS.get(_norm(level_needed))
        actual = spoken.get(_norm(language))
        if needed is None:
            result.unknown.append(f"Published {language} level '{level_needed}' is not recognized.")
        elif needed == 0:
            result.passed.append(f"{language} is not required.")
        elif actual is None:
            result.failed.append(f"Required {language} ({level_needed}) is not listed in your profile.")
        elif PROFICIENCY_LEVELS.get(_norm(actual)) is None:
            result.unknown.append(f"Your {language} level '{actual}' is not recognized.")
        else:
            result.check(PROFICIENCY_LEVELS[_norm(actual)] >= needed,
                         f"{language} level {actual} meets {level_needed}.", f"{language} level {actual} is below {level_needed}.")


def evaluate_eligibility(student: Any, opportunity: Any) -> dict[str, Any]:
    result = _Result()
    for rule in (_check_degree, _check_major, _check_nationality, _check_gpa, _check_languages):
        rule(student, opportunity, result)
    status = "ineligible" if result.failed else "uncertain" if result.unknown else "eligible"
    return {"status": status, "passed": result.passed, "failed": result.failed, "unknown": result.unknown}
