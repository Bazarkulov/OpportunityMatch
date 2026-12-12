"""Combine eligibility and relevance into the feed and the dashboard."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.eligibility import evaluate_eligibility
from backend.matching import score_relevance
from backend.models import Opportunity, SavedOpportunity, StudentProfile, User
from backend.schemas import OpportunityOut

CLOSING_SOON_DAYS = 30

# Profile fields shown on the dashboard; the first five are used by eligibility rules.
PROFILE_FIELDS = {
    "degree_level": "Degree level", "major": "Major", "nationality": "Nationality", "gpa": "GPA", "languages": "Languages",
    "university": "University", "academic_year": "Academic year", "skills": "Skills", "interests": "Interests",
    "preferred_opportunity_types": "Preferred opportunity types", "preferred_locations": "Preferred locations",
}
ELIGIBILITY_FIELDS = {"degree_level", "major", "nationality", "gpa", "languages"}


def open_opportunities():
    """Active listings whose deadline (if any) has not passed."""
    return select(Opportunity).where(
        Opportunity.active.is_(True),
        or_(Opportunity.deadline.is_(None), Opportunity.deadline >= date.today()),
    )


def saved_ids(db: Session, user_id: str) -> set[str]:
    return set(db.scalars(select(SavedOpportunity.opportunity_id).where(SavedOpportunity.user_id == user_id)))


def opportunity_out(opportunity: Opportunity, saved: bool = False) -> OpportunityOut:
    result = OpportunityOut.model_validate(opportunity)
    result.saved = saved
    return result


def build_recommendation(profile: StudentProfile, opportunity: Opportunity, saved: bool) -> dict[str, Any]:
    return {
        "opportunity": opportunity_out(opportunity, saved),
        "eligibility": evaluate_eligibility(profile, opportunity),
        "match": score_relevance(profile, opportunity),
    }


def recommend(db: Session, user: User, include_ineligible: bool = False) -> list[dict[str, Any]]:
    """Score every open listing for the user: best match first, ineligible listings last."""
    saved = saved_ids(db, user.id)
    results = [build_recommendation(user.profile, item, item.id in saved) for item in db.scalars(open_opportunities())]
    if not include_ineligible:
        results = [r for r in results if r["eligibility"]["status"] != "ineligible"]
    results.sort(key=lambda r: (r["eligibility"]["status"] == "ineligible", -r["match"]["overall_score"], r["opportunity"].title))
    return results


def profile_completeness(profile: StudentProfile | None) -> dict[str, Any]:
    if profile is None:
        labels = list(PROFILE_FIELDS.values())
        return {"has_profile": False, "percent": 0, "missing": labels,
                "missing_for_eligibility": [PROFILE_FIELDS[f] for f in PROFILE_FIELDS if f in ELIGIBILITY_FIELDS]}
    missing = [name for name in PROFILE_FIELDS if getattr(profile, name) in (None, "", [], {})]
    return {
        "has_profile": True,
        "percent": round(100 * (len(PROFILE_FIELDS) - len(missing)) / len(PROFILE_FIELDS)),
        "missing": [PROFILE_FIELDS[name] for name in missing],
        "missing_for_eligibility": [PROFILE_FIELDS[name] for name in missing if name in ELIGIBILITY_FIELDS],
    }


def dashboard(db: Session, user: User, days: int = CLOSING_SOON_DAYS) -> dict[str, Any]:
    completeness = profile_completeness(user.profile)
    saved_count = len(saved_ids(db, user.id))
    if user.profile is None:
        counts = {"eligible": 0, "uncertain": 0, "ineligible": 0, "saved": saved_count, "closing_soon": 0}
        return {"profile": completeness, "counts": counts, "closing_soon_days": days, "closing_soon": [], "top_matches": []}

    everything = recommend(db, user, include_ineligible=True)
    open_to_user = [r for r in everything if r["eligibility"]["status"] != "ineligible"]
    last_day = date.today() + timedelta(days=days)
    closing = sorted(
        (r for r in open_to_user if r["opportunity"].deadline and r["opportunity"].deadline <= last_day),
        key=lambda r: r["opportunity"].deadline,
    )
    counts = {status: sum(r["eligibility"]["status"] == status for r in everything) for status in ("eligible", "uncertain", "ineligible")}
    counts.update(saved=saved_count, closing_soon=len(closing))
    return {
        "profile": completeness,
        "counts": counts,
        "closing_soon_days": days,
        "closing_soon": closing[:6],
        "top_matches": open_to_user[:3],
    }
