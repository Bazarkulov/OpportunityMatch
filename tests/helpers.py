"""Shared test data."""
from datetime import date, timedelta

from backend.database import SessionLocal
from backend.models import Opportunity
from backend.normalization import RawOpportunity, normalize

PROFILE = {
    "degree_level": "Bachelor's", "university": "Example University", "major": "Robotics", "academic_year": "Third year",
    "nationality": "Kazakhstan", "gpa": 3.7, "gpa_scale": 4.0, "languages": {"English": "Professional Fluency"},
    "skills": ["Python", "ROS2", "Computer Vision"], "interests": ["Robotics"],
    "preferred_opportunity_types": ["Research Internship"], "preferred_locations": ["Germany"],
    "remote_preference": False, "extra_data": {},
}


def register(client, email="student@example.com"):
    response = client.post("/api/auth/register", json={"email": email, "password": "strong-password"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def add_opportunity(external_id="live-1", title="Robotics Research Internship", text="Undergraduate research internship using Python, ROS2 and Computer Vision.",
                    location="Munich, Germany", **structured) -> str:
    raw = RawOpportunity(external_id, title, "University Robotics Lab", "test-source", f"https://example.edu/jobs/{external_id}",
                         location, text, structured=structured or None)
    with SessionLocal() as db:
        opportunity = Opportunity(**normalize(raw))
        db.add(opportunity)
        db.commit()
        return opportunity.id


def days_from_today(days: int) -> date:
    return date.today() + timedelta(days=days)
