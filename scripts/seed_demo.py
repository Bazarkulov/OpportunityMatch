"""Demo account for presentations and manual testing:  python -m scripts.seed_demo

Creates (or recreates) one account that has used every part of StudentHub:
  - a complete profile, so the feed, eligibility and dashboard are filled;
  - saved listings and applications in every stage (tracked listings and ones added by hand);
  - courses, exams (one already taken), weekly availability, days off, a generated study plan with a
    week of history: done sessions, a missed session and a study streak;
  - to-do tasks of every category and priority: overdue, today, upcoming, without a date, and done.

All dates are relative to today, so the account looks current whenever the script runs. Running it
again deletes the old demo account first (with all its data) and creates it fresh.

The script uses the database in DATABASE_URL (from .env). To fill the hosted database instead, set
DATABASE_URL to the Neon connection string for this one command. Run `python -m backend.collect` first
so there are listings to save and track; without them those parts are skipped.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete

from backend.database import SessionLocal
from backend.main import app
from backend.models import DayOff, Exam, StudyTask, User

EMAIL = "demo@example.com"
PASSWORD = "StudentHub2026"

TODAY = date.today()


def day(offset: int) -> date:
    return TODAY + timedelta(days=offset)


def iso(offset: int | None) -> str | None:
    return None if offset is None else day(offset).isoformat()


def at(offset: int, hour: int) -> datetime:
    """A moment on a past or future day, used for done_at of history rows."""
    return datetime.combine(day(offset), time(hour), tzinfo=timezone.utc)


PROFILE = {
    "degree_level": "Bachelor's", "university": "StudentHub Demo University", "major": "Computer Science",
    "academic_year": "Third year", "nationality": "Kazakhstan", "gpa": 3.9, "gpa_scale": 4.5,
    "languages": {"English": "Professional Fluency", "Russian": "Native", "Korean": "Conversational"},
    "skills": ["Python", "SQL", "React", "TypeScript", "Machine Learning", "Data Analysis", "Git", "Java"],
    "interests": ["Artificial Intelligence", "Data Science", "Software Engineering", "Robotics"],
    "preferred_opportunity_types": ["Internship", "Research Internship", "Scholarship", "Exchange Program"],
    "preferred_locations": ["Seoul", "Remote", "Singapore", "New York"],
    "remote_preference": None, "extra_data": {},
}

# name, code, instructor
COURSES = [
    ("Software Engineering", "ISE4133", "Prof. Lee"),
    ("Calculus II", "MAT2002", "Prof. Kim"),
    ("Physics I", "PHY1001", "Prof. Park"),
    ("Database Systems", "CSE3207", None),
    ("Academic English", "ENG1010", "Dr. Smith"),
]

# course, days from today, difficulty
EXAMS = [
    ("Calculus II", 3, 5),
    ("Physics I", 6, 3),
    ("Software Engineering", 9, 4),
    ("Database Systems", 13, 3),
]
PAST_EXAM = ("Academic English", -5, 2)  # already taken: shows history, not in the plan

# Study history before today: (course, days from today, hours, done)
HISTORY = [
    ("Academic English", -9, 2, True), ("Academic English", -8, 2, True), ("Academic English", -7, 2, True),
    ("Calculus II", -6, 2, True), ("Software Engineering", -6, 1, True),
    ("Physics I", -5, 2, False),  # missed: breaks the streak and counts as a missed session
    ("Calculus II", -4, 3, True), ("Software Engineering", -4, 1, True),
    ("Physics I", -3, 2, True),
    ("Calculus II", -2, 2, True), ("Database Systems", -2, 1, True),
    ("Physics I", -1, 1, False),  # missed yesterday, but other sessions that day were done
    ("Calculus II", -1, 3, True),
]

# title, category, priority, days from today (None = no date), start, end, location, course, done, notes
TASKS = [
    ("Submit final project report", "assignment", "high", 2, "23:00", None, None, "Software Engineering", False,
     "3–5 pages; include the test results and the AI-assistance note."),
    ("Record demo video", "assignment", "high", 1, None, None, None, "Software Engineering", False, "Use this demo account."),
    ("Problem set 9", "assignment", "normal", -1, None, None, None, "Calculus II", False, None),
    ("Lab report 6", "assignment", "normal", -3, None, None, None, "Physics I", True, None),
    ("SQL homework: joins", "assignment", "normal", 5, "18:00", None, None, "Database Systems", False, None),
    ("Essay draft", "assignment", "low", 11, None, None, None, "Academic English", False, None),
    ("Read chapter 7", "assignment", "low", None, None, None, None, "Physics I", False, None),
    ("Team meeting: final review", "meeting", "high", 0, "14:00", "15:30", "Library room 3", "Software Engineering", False,
     "Agree on who presents which part."),
    ("Office hours with Prof. Kim", "meeting", "normal", 1, "10:00", "10:30", "Engineering bldg 401", "Calculus II", False, None),
    ("Club meeting", "meeting", "low", 4, "19:00", "20:30", "Student center", None, False, None),
    ("Advisor meeting", "meeting", "normal", -2, "11:00", "11:30", "Room 512", None, True, None),
    ("Grocery shopping", "errand", "low", 0, "18:30", "19:15", "E-Mart", None, True, None),
    ("Pick up student ID", "errand", "normal", 3, "11:00", None, "Admin office", None, False, None),
    ("Buy a birthday gift", "errand", "normal", -1, None, None, None, None, False, "For Aida, Saturday."),
    ("Bank: renew card", "errand", "normal", 8, "13:00", "13:30", "KB Bank", None, False, None),
    ("Laundry", "housework", "low", 1, "20:00", "21:00", None, None, False, None),
    ("Clean the room", "housework", "low", 5, None, None, None, None, False, None),
    ("Pay the rent", "housework", "high", -4, None, None, None, None, True, None),
    ("Gym", "personal", "low", 2, "07:30", "08:30", "Campus gym", None, False, None),
    ("Call family", "personal", "normal", 0, "21:00", "21:30", None, None, False, None),
    ("Dentist appointment", "personal", "normal", 7, "16:00", "17:00", "City dental clinic", None, False, None),
    ("Renew visa documents", "other", "high", 10, None, None, "Immigration office", None, False, "Bring passport and enrollment certificate."),
    ("Back up laptop", "other", "low", None, None, None, None, None, False, None),
]

# Applications added by hand: title, organization, url, status, deadline (days), notes
MANUAL_APPLICATIONS = [
    ("Teaching Assistant, Intro to Programming", "University CS Department", None, "interview", 4,
     "Interview Friday 15:00 with the course coordinator."),
    ("Summer Research Intern", "AI Lab, StudentHub Demo University", "https://example.org/research", "planning", 8,
     "Ask Prof. Lee for a recommendation letter."),
    ("Backend Developer Intern", "Local startup", None, "rejected", None, "Rejected after the coding test. Practise SQL."),
    ("Exchange semester", "Partner university in Germany", None, "offer", None, "Accepted! Confirm by the end of the month."),
    ("Campus ambassador", "Student union", None, "applied", 12, "Sent CV and motivation letter."),
]


def delete_demo_user() -> bool:
    with SessionLocal() as db:
        result = db.execute(delete(User).where(User.email == EMAIL))  # every table cascades from users
        db.commit()
        return result.rowcount > 0


def ok(response):
    if response.status_code >= 400:
        raise SystemExit(f"{response.request.method} {response.request.url.path} failed: {response.status_code} {response.text}")
    return response.json() if response.content else None


def main() -> None:
    replaced = delete_demo_user()
    with TestClient(app) as client:
        token = ok(client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD}))["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        user_id = ok(client.get("/api/auth/me"))["id"]

        # Profile
        ok(client.put("/api/profile", json=PROFILE))

        # Courses and exams
        courses = {name: ok(client.post("/api/courses", json={"name": name, "code": code, "instructor": teacher}))["id"]
                   for name, code, teacher in COURSES}
        exams = {name: ok(client.post("/api/planner/exams", json={"course_id": courses[name], "exam_date": iso(offset),
                                                                  "difficulty": difficulty}))["id"]
                 for name, offset, difficulty in EXAMS}

        # Availability: weekday hours Mon..Sun and a day off
        ok(client.put("/api/planner/availability", json={"weekday_hours": [3, 3, 2, 3, 2, 6, 5]}))
        ok(client.post("/api/planner/days-off", json={"day": iso(5), "reason": "Part-time job"}))

        # History: the exam already taken and the past study sessions (the API only plans from today on)
        with SessionLocal() as db:
            name, offset, difficulty = PAST_EXAM
            past = Exam(user_id=user_id, subject=name, course_id=courses[name], exam_date=day(offset), difficulty=difficulty)
            db.add(past)
            db.add(DayOff(user_id=user_id, day=day(-10), reason="Sick day"))  # the API accepts only future days
            db.flush()
            exams[name] = past.id
            db.add_all(StudyTask(user_id=user_id, exam_id=exams[name], day=day(offset), hours=hours, done=True,
                                 done_at=at(offset, 20))
                       for name, offset, hours, done in HISTORY if done)
            db.commit()

        # The plan from today on; done hours above count towards each exam
        plan = ok(client.post("/api/planner/plan", json={"today": TODAY.isoformat()}))

        # Missed sessions are added after planning, because generating a plan replaces sessions not done
        with SessionLocal() as db:
            db.add_all(StudyTask(user_id=user_id, exam_id=exams[name], day=day(offset), hours=hours, done=False)
                       for name, offset, hours, done in HISTORY if not done)
            db.commit()

        # Today: the first session is done, the rest is still open
        today_sessions = next((d["tasks"] for d in plan["days"] if d["day"] == TODAY.isoformat()), [])
        if today_sessions:
            ok(client.patch(f"/api/planner/tasks/{today_sessions[0]['id']}?today={TODAY.isoformat()}", json={"done": True}))

        # To-do
        for title, category, priority, offset, start, end, place, course, done, notes in TASKS:
            task = ok(client.post("/api/tasks", json={
                "title": title, "category": category, "priority": priority, "due_date": iso(offset),
                "start_time": start, "end_time": end, "location": place, "notes": notes,
                "course_id": courses.get(course) if course else None}))
            if done:
                ok(client.patch(f"/api/tasks/{task['id']}/done", json={"done": True}))

        # Opportunities: save and track listings that suit the profile
        listings = [r["opportunity"] for r in ok(client.get("/api/recommendations?limit=500"))]
        with_deadline = sorted((o for o in listings if o["deadline"]), key=lambda o: o["deadline"])
        without_deadline = [o for o in listings if not o["deadline"]]
        tracked = (with_deadline[:3] + without_deadline[:3])
        stages = ["planning", "applied", "interview", "applied", "offer", "rejected"]
        notes = ["Need two recommendation letters.", "Submitted online.", "Technical interview next week.",
                 "Waiting for an answer.", "Offer received, reply by Friday.", "Position filled."]
        for listing, status, note in zip(tracked, stages, notes):
            application = ok(client.post("/api/applications", json={"opportunity_id": listing["id"]}))
            ok(client.patch(f"/api/applications/{application['id']}", json={"status": status, "notes": note}))
        # Saved but not tracked yet: their deadlines show on the calendar as "closes"
        saved = with_deadline[3:6] + without_deadline[3:5] + tracked[:2]
        for listing in saved:
            ok(client.post(f"/api/saved/{listing['id']}"))

        for title, organization, url, status, offset, note in MANUAL_APPLICATIONS:
            ok(client.post("/api/applications", json={"title": title, "organization": organization, "url": url,
                                                      "status": status, "deadline": iso(offset), "notes": note}))

        # Summary
        stats = ok(client.get(f"/api/planner/stats?today={TODAY.isoformat()}"))
        calendar = ok(client.get(f"/api/calendar?start={iso(-14)}&end={iso(30)}&today={TODAY.isoformat()}"))
        print("Demo account", "recreated" if replaced else "created")
        print(f"  email:    {EMAIL}")
        print(f"  password: {PASSWORD}")
        print(f"  courses {len(courses)}, exams {len(exams)}, tasks {len(TASKS)}, "
              f"applications {len(ok(client.get('/api/applications')))}, saved {len(ok(client.get('/api/saved')))}")
        print(f"  study streak {stats['streak_days']} days, {stats['done_hours_total']} h done, "
              f"{stats['sessions_missed']} missed sessions, calendar items (2 weeks back, 30 days ahead): {len(calendar)}")
        if not listings:
            print("  No listings found: run `python -m backend.collect`, then run this script again.")


if __name__ == "__main__":
    main()
