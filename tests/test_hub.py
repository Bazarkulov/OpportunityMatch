"""Courses, to-do tasks, the application tracker and the combined calendar (PostgreSQL)."""
from sqlalchemy import inspect, text

from backend.database import create_tables, engine
from tests.helpers import add_opportunity, days_from_today, register


def iso(days: int) -> str:
    return days_from_today(days).isoformat()


# --- Database migration -------------------------------------------------------------------------

def test_startup_adds_the_exam_course_column_to_an_old_database():
    # A database from before courses existed has no exams.course_id; starting the app must add it.
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE exams DROP COLUMN course_id"))
    create_tables()
    create_tables()  # safe to run again
    assert "course_id" in {column["name"] for column in inspect(engine).get_columns("exams")}


# --- Courses ------------------------------------------------------------------------------------

def test_courses_and_exams(client):
    headers = register(client)
    course = client.post("/api/courses", headers=headers, json={"name": " Software  Engineering ", "code": "ISE4133"}).json()
    assert course["name"] == "Software Engineering" and course["code"] == "ISE4133" and course["exam_count"] == 0
    assert client.post("/api/courses", headers=headers, json={"name": "software engineering"}).status_code == 409

    # An exam for an existing course, and one that creates a course on the way.
    exam = client.post("/api/planner/exams", headers=headers,
                       json={"course_id": course["id"], "exam_date": iso(5), "difficulty": 3}).json()
    assert exam["subject"] == "Software Engineering" and exam["course_id"] == course["id"]
    physics = client.post("/api/planner/exams", headers=headers, json={"new_course": "Physics", "exam_date": iso(6), "difficulty": 2})
    assert physics.status_code == 201
    again = client.post("/api/planner/exams", headers=headers, json={"new_course": "physics", "exam_date": iso(9), "difficulty": 2}).json()
    assert again["course_id"] == physics.json()["course_id"]  # reused, not duplicated
    assert [c["name"] for c in client.get("/api/courses", headers=headers).json()] == ["Physics", "Software Engineering"]

    both = {"course_id": course["id"], "new_course": "Math", "exam_date": iso(5), "difficulty": 3}
    assert client.post("/api/planner/exams", headers=headers, json=both).status_code == 422

    # Renaming a course renames its exams; deleting it keeps them.
    client.put(f"/api/courses/{course['id']}", headers=headers, json={"name": "Software Eng.", "code": "ISE4133"})
    exams = client.get("/api/planner/exams", headers=headers).json()
    assert "Software Eng." in [e["subject"] for e in exams]
    assert client.delete(f"/api/courses/{course['id']}", headers=headers).status_code == 204
    kept = next(e for e in client.get("/api/planner/exams", headers=headers).json() if e["id"] == exam["id"])
    assert kept["subject"] == "Software Eng." and kept["course_id"] is None


def test_courses_are_private(client):
    alice = register(client, "alice@example.com")
    bob = register(client, "bob@example.com")
    course = client.post("/api/courses", headers=alice, json={"name": "Math"}).json()
    assert client.get("/api/courses", headers=bob).json() == []
    assert client.post("/api/planner/exams", headers=bob, json={"course_id": course["id"], "exam_date": iso(3), "difficulty": 1}).status_code == 404
    assert client.post("/api/tasks", headers=bob, json={"title": "x", "course_id": course["id"]}).status_code == 404
    assert client.delete(f"/api/courses/{course['id']}", headers=bob).status_code == 404


# --- To-do tasks --------------------------------------------------------------------------------

def test_tasks_crud_and_order(client):
    headers = register(client)
    course = client.post("/api/courses", headers=headers, json={"name": "Databases"}).json()
    meeting = client.post("/api/tasks", headers=headers, json={
        "title": "Team meeting", "category": "meeting", "due_date": iso(1), "start_time": "14:00", "end_time": "15:30",
        "location": "Library room 3"}).json()
    assert meeting["start_time"] == "14:00:00" and meeting["category"] == "meeting"
    report = client.post("/api/tasks", headers=headers, json={
        "title": "Lab report", "category": "assignment", "priority": "high", "due_date": iso(1), "course_id": course["id"]}).json()
    assert report["course_name"] == "Databases"
    client.post("/api/tasks", headers=headers, json={"title": "Clean the room", "category": "housework"})

    titles = [t["title"] for t in client.get("/api/tasks", headers=headers).json()]
    assert titles == ["Lab report", "Team meeting", "Clean the room"]  # no time first, then by time; undated last

    done = client.patch(f"/api/tasks/{report['id']}/done", headers=headers, json={"done": True}).json()
    assert done["done"] is True
    assert [t["title"] for t in client.get("/api/tasks?status=open", headers=headers).json()] == ["Team meeting", "Clean the room"]
    assert client.get("/api/courses", headers=headers).json()[0]["open_task_count"] == 0

    edited = client.put(f"/api/tasks/{meeting['id']}", headers=headers, json={**meeting, "title": "Team meeting (moved)", "start_time": "16:00", "end_time": None})
    assert edited.status_code == 200 and edited.json()["end_time"] is None
    assert client.delete(f"/api/tasks/{meeting['id']}", headers=headers).status_code == 204
    assert client.delete(f"/api/tasks/{meeting['id']}", headers=headers).status_code == 404


def test_task_validation(client):
    headers = register(client)
    bad = [
        {"title": "  "},
        {"title": "x", "category": "party"},
        {"title": "x", "start_time": "10:00"},  # time without a date
        {"title": "x", "due_date": iso(1), "end_time": "10:00"},  # end without start
        {"title": "x", "due_date": iso(1), "start_time": "10:00", "end_time": "09:00"},
    ]
    for body in bad:
        assert client.post("/api/tasks", headers=headers, json=body).status_code == 422, body


# --- Application tracker ------------------------------------------------------------------------

def test_track_listing_and_move_through_pipeline(client):
    headers = register(client)
    opportunity_id = add_opportunity("app-1", "Data Science Intern", deadline=days_from_today(20))
    tracked = client.post("/api/applications", headers=headers, json={"opportunity_id": opportunity_id})
    assert tracked.status_code == 201
    application = tracked.json()
    assert application["title"] == "Data Science Intern" and application["status"] == "planning"
    assert application["deadline"] == iso(20) and application["applied_on"] is None
    assert client.post("/api/applications", headers=headers, json={"opportunity_id": opportunity_id}).status_code == 409

    applied = client.patch(f"/api/applications/{application['id']}", headers=headers, json={"status": "applied", "notes": "Sent CV"}).json()
    assert applied["status"] == "applied" and applied["applied_on"] is not None and applied["notes"] == "Sent CV"
    assert client.patch(f"/api/applications/{application['id']}", headers=headers, json={"status": "hired"}).status_code == 422


def test_manual_application_and_validation(client):
    headers = register(client)
    manual = client.post("/api/applications", headers=headers, json={
        "title": "Teaching Assistant", "organization": "My University", "url": "https://example.edu/ta", "status": "interview"})
    assert manual.status_code == 201 and manual.json()["applied_on"] is not None
    client.post("/api/applications", headers=headers, json={"title": "Summer School", "organization": "KAIST"})
    assert [a["status"] for a in client.get("/api/applications", headers=headers).json()] == ["planning", "interview"]

    assert client.post("/api/applications", headers=headers, json={"title": "No organization"}).status_code == 422
    assert client.post("/api/applications", headers=headers, json={"title": "x", "organization": "y", "url": "javascript:alert(1)"}).status_code == 422
    other = register(client, "other@example.com")
    assert client.delete(f"/api/applications/{manual.json()['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/applications/{manual.json()['id']}", headers=headers).status_code == 204


# --- Calendar -----------------------------------------------------------------------------------

def test_calendar_combines_every_module(client):
    headers = register(client)
    client.post("/api/planner/exams", headers=headers, json={"new_course": "Physics", "exam_date": iso(4), "difficulty": 1})
    client.post("/api/planner/plan", headers=headers, json={})
    client.post("/api/planner/days-off", headers=headers, json={"day": iso(2), "reason": "Trip"})
    client.post("/api/tasks", headers=headers, json={"title": "Dentist", "category": "errand", "due_date": iso(1), "start_time": "09:30"})
    client.post("/api/tasks", headers=headers, json={"title": "Someday task"})  # no date: not on the calendar
    client.post("/api/applications", headers=headers, json={"title": "TA job", "organization": "Uni", "deadline": iso(3)})
    saved_id = add_opportunity("saved-1", "Saved Fellowship", deadline=days_from_today(5))
    tracked_id = add_opportunity("tracked-1", "Tracked Internship", deadline=days_from_today(6))
    client.post(f"/api/saved/{saved_id}", headers=headers)
    client.post(f"/api/saved/{tracked_id}", headers=headers)
    client.post("/api/applications", headers=headers, json={"opportunity_id": tracked_id})

    items = client.get(f"/api/calendar?start={iso(0)}&end={iso(10)}", headers=headers).json()
    kinds = {i["kind"] for i in items}
    assert kinds == {"exam", "study", "task", "application", "deadline", "day_off"}
    titles = [i["title"] for i in items]
    assert "Someday task" not in titles
    assert "Saved Fellowship" in titles and titles.count("Tracked Internship") == 1  # tracked: shown once, as an application
    dentist = next(i for i in items if i["title"] == "Dentist")
    assert dentist["start_time"] == "09:30:00" and dentist["link"] == "/todo" and dentist["subtitle"].startswith("Errand")
    assert items == sorted(items, key=lambda i: i["day"])

    assert client.get(f"/api/calendar?start={iso(5)}&end={iso(0)}", headers=headers).status_code == 422
    assert client.get(f"/api/calendar?start={iso(0)}&end={iso(200)}", headers=headers).status_code == 422

    ics = client.get("/api/calendar/export.ics", headers=headers).text
    assert f"DTSTART:{days_from_today(1):%Y%m%d}T093000" in ics and "SUMMARY:Exam: Physics" in ics
    assert "Trip" not in ics  # days off are not exported
