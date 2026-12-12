"""End-to-end check against the real database:  python -m scripts.smoke_test

Registers a throwaway user, fills a profile, reads the feed and dashboard, saves and unsaves a
listing, sets study availability, plans two exams in the study planner, ticks one session off, reads the
statistics and the calendar export, then deletes the user again. Run `python -m backend.collect` first.
"""
from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.database import SessionLocal
from backend.main import app
from backend.models import Opportunity, User

PROFILE = {
    "degree_level": "Bachelor's", "university": "Smoke Test University", "major": "Computer Science", "academic_year": "Third year",
    "nationality": "Kazakhstan", "gpa": 3.7, "gpa_scale": 4.0, "languages": {"English": "Professional Fluency"},
    "skills": ["Python", "SQL", "Machine Learning"], "interests": ["Artificial Intelligence", "Robotics"],
    "preferred_opportunity_types": ["Internship", "Scholarship"], "preferred_locations": ["Seoul", "Remote"],
    "remote_preference": None, "extra_data": {},
}


def main() -> None:
    with SessionLocal() as db:
        if db.scalar(select(Opportunity.id).where(Opportunity.active.is_(True))) is None:
            raise SystemExit("No active opportunities. Run: python -m backend.collect")

    email = f"smoke-{uuid4()}@example.com"
    try:
        with TestClient(app) as client:
            registered = client.post("/api/auth/register", json={"email": email, "password": "smoke-test-password"})
            registered.raise_for_status()
            headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}

            client.put("/api/profile", headers=headers, json=PROFILE).raise_for_status()
            feed = client.get("/api/recommendations?limit=500", headers=headers)
            feed.raise_for_status()
            if not feed.json():
                raise RuntimeError("The collection produced no recommendations for the smoke-test profile")
            top = feed.json()[0]
            opportunity_id = top["opportunity"]["id"]

            client.get(f"/api/recommendations/{opportunity_id}", headers=headers).raise_for_status()
            client.post(f"/api/saved/{opportunity_id}", headers=headers).raise_for_status()
            dashboard = client.get("/api/dashboard", headers=headers)
            dashboard.raise_for_status()
            assert dashboard.json()["counts"]["saved"] == 1
            client.delete(f"/api/saved/{opportunity_id}", headers=headers).raise_for_status()

            # ExamSprint: availability -> add exams -> generate plan -> tick off a session -> stats + calendar.
            client.put("/api/planner/availability", headers=headers, json={"weekday_hours": [3, 3, 3, 3, 3, 6, 6]}).raise_for_status()
            for subject, days, difficulty in (("Calculus", 4, 4), ("Physics", 7, 2)):
                exam = {"subject": subject, "exam_date": (date.today() + timedelta(days=days)).isoformat(), "difficulty": difficulty}
                client.post("/api/planner/exams", headers=headers, json=exam).raise_for_status()
            plan = client.post("/api/planner/plan", headers=headers, json={})
            plan.raise_for_status()
            first_task = plan.json()["days"][0]["tasks"][0]
            ticked = client.patch(f"/api/planner/tasks/{first_task['id']}", headers=headers, json={"done": True})
            ticked.raise_for_status()
            assert ticked.json()["progress"]["done_hours"] == first_task["hours"]
            stats = client.get("/api/planner/stats", headers=headers)
            stats.raise_for_status()
            calendar = client.get("/api/planner/calendar.ics", headers=headers)
            calendar.raise_for_status()
            assert "BEGIN:VEVENT" in calendar.text

            statuses = [r["eligibility"]["status"] for r in feed.json()]
            print({
                "workflow": "passed",
                "recommendations": len(statuses),
                "eligible": statuses.count("eligible"),
                "uncertain": statuses.count("uncertain"),
                "closing_soon": dashboard.json()["counts"]["closing_soon"],
                "top_title": top["opportunity"]["title"],
                "top_score": top["match"]["overall_score"],
                "study_hours_planned": ticked.json()["progress"]["total_hours"],
                "study_progress_percent": ticked.json()["progress"]["percent"],
                "study_streak_days": stats.json()["streak_days"],
                "calendar_events": calendar.text.count("BEGIN:VEVENT"),
            })
    finally:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email))
            if user:
                db.delete(user)
                db.commit()


if __name__ == "__main__":
    main()
