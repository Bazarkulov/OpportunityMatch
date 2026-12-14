"""ExamSprint API: add exams -> generate plan -> tick off sessions (PostgreSQL)."""
from tests.helpers import days_from_today, register


def add_exam(client, headers, subject="Math", days=7, difficulty=3):
    response = client.post("/api/planner/exams", headers=headers,
                           json={"subject": subject, "exam_date": days_from_today(days).isoformat(), "difficulty": difficulty})
    assert response.status_code == 201, response.text
    return response.json()


def test_add_exam_appears_in_list(client):
    headers = register(client)
    created = add_exam(client, headers, "  Linear   Algebra ", days=10, difficulty=4)
    assert created["subject"] == "Linear Algebra"
    assert created["days_left"] == 10 and created["target_hours"] == 12 and created["unscheduled_hours"] == 12

    exams = client.get("/api/planner/exams", headers=headers).json()
    assert [e["subject"] for e in exams] == ["Linear Algebra"]


def test_invalid_exams_are_rejected(client):
    headers = register(client)
    cases = [
        {"subject": "Math", "exam_date": days_from_today(5).isoformat(), "difficulty": 6},
        {"subject": "Math", "exam_date": days_from_today(5).isoformat(), "difficulty": 0},
        {"subject": "   ", "exam_date": days_from_today(5).isoformat(), "difficulty": 3},
        {"subject": "Math", "exam_date": days_from_today(-1).isoformat(), "difficulty": 3},
        {"subject": "Math", "exam_date": days_from_today(400).isoformat(), "difficulty": 3},
    ]
    for body in cases:
        assert client.post("/api/planner/exams", headers=headers, json=body).status_code == 422, body
    assert client.get("/api/planner/exams", headers=headers).json() == []


def test_generate_plan_spreads_hours_and_marks_progress(client):
    headers = register(client)
    math = add_exam(client, headers, "Math", days=3, difficulty=3)  # 9 h over 3 days
    add_exam(client, headers, "Physics", days=5, difficulty=1)  # 3 h

    plan = client.get("/api/planner/plan", headers=headers).json()
    assert plan["outdated"] is True and plan["days"] == []

    plan = client.post("/api/planner/plan", headers=headers, json={"daily_hours": 6}).json()
    assert plan["outdated"] is False
    assert plan["progress"] == {"done_hours": 0, "total_hours": 12, "percent": 0}
    assert all(day["total_hours"] <= 6 for day in plan["days"])
    assert {e["subject"]: e["planned_hours"] for e in plan["exams"]} == {"Math": 9, "Physics": 3}
    first_day = plan["days"][0]
    assert first_day["day"] == days_from_today(0).isoformat()
    assert first_day["tasks"][0]["subject"] == "Math"  # nearest exam listed first

    math_task = next(t for t in first_day["tasks"] if t["exam_id"] == math["id"])
    plan = client.patch(f"/api/planner/tasks/{math_task['id']}", headers=headers, json={"done": True}).json()
    assert plan["progress"]["done_hours"] == math_task["hours"]
    assert plan["progress"]["percent"] == round(100 * math_task["hours"] / 12)

    # Regenerating keeps the done session and does not plan those hours twice.
    plan = client.post("/api/planner/plan", headers=headers, json={"daily_hours": 6}).json()
    done = [t for d in plan["days"] for t in d["tasks"] if t["done"]]
    assert [t["id"] for t in done] == [math_task["id"]]
    assert next(e for e in plan["exams"] if e["subject"] == "Math")["planned_hours"] == 9

    plan = client.patch(f"/api/planner/tasks/{math_task['id']}", headers=headers, json={"done": False}).json()
    assert plan["progress"]["done_hours"] == 0


def test_too_little_time_is_reported(client):
    headers = register(client)
    add_exam(client, headers, "Chemistry", days=1, difficulty=5)  # 15 h needed, 2 h/day, 1 day
    plan = client.post("/api/planner/plan", headers=headers, json={"daily_hours": 2}).json()
    assert plan["exams"][0]["planned_hours"] == 2
    assert plan["exams"][0]["unscheduled_hours"] == 13


def test_deleting_an_exam_removes_its_sessions(client):
    headers = register(client)
    exam = add_exam(client, headers)
    client.post("/api/planner/plan", headers=headers, json={})
    assert client.delete(f"/api/planner/exams/{exam['id']}", headers=headers).status_code == 204
    plan = client.get("/api/planner/plan", headers=headers).json()
    assert plan["exams"] == [] and plan["days"] == [] and plan["progress"]["total_hours"] == 0


def test_students_only_see_their_own_planner(client):
    alice = register(client, "alice@example.com")
    bob = register(client, "bob@example.com")
    exam = add_exam(client, alice)
    task_id = client.post("/api/planner/plan", headers=alice, json={}).json()["days"][0]["tasks"][0]["id"]

    assert client.get("/api/planner/plan", headers=bob).json()["exams"] == []
    assert client.delete(f"/api/planner/exams/{exam['id']}", headers=bob).status_code == 404
    assert client.patch(f"/api/planner/tasks/{task_id}", headers=bob, json={"done": True}).status_code == 404
    assert client.delete("/api/planner/exams/not-a-uuid", headers=alice).status_code == 404


def test_planner_requires_login_and_a_plausible_today(client):
    assert client.get("/api/planner/plan").status_code == 401
    headers = register(client)
    assert client.get(f"/api/planner/plan?today={days_from_today(1).isoformat()}", headers=headers).status_code == 200
    assert client.get(f"/api/planner/plan?today={days_from_today(5).isoformat()}", headers=headers).status_code == 422


# --- Editing exams, availability, days off ------------------------------------------------------

def test_edit_exam_marks_plan_outdated_and_drops_sessions_after_new_date(client):
    headers = register(client)
    exam = add_exam(client, headers, "Math", days=6, difficulty=2)
    client.post("/api/planner/plan", headers=headers, json={})

    edited = client.patch(f"/api/planner/exams/{exam['id']}", headers=headers,
                          json={"exam_date": days_from_today(2).isoformat(), "difficulty": 4, "subject": "Calculus"})
    assert edited.status_code == 200
    assert edited.json()["subject"] == "Calculus" and edited.json()["target_hours"] == 12

    plan = client.get("/api/planner/plan", headers=headers).json()
    assert plan["outdated"] is True
    assert all(d["day"] < days_from_today(2).isoformat() for d in plan["days"])

    plan = client.post("/api/planner/plan", headers=headers, json={}).json()
    assert plan["outdated"] is False
    assert client.patch(f"/api/planner/exams/{exam['id']}", headers=headers, json={"difficulty": 9}).status_code == 422
    assert client.patch(f"/api/planner/exams/{exam['id']}", headers=headers,
                        json={"exam_date": days_from_today(-1).isoformat()}).status_code == 422


def test_weekly_availability_is_used_by_the_plan(client):
    headers = register(client)
    assert client.get("/api/planner/availability", headers=headers).json() == {
        "weekday_hours": [6] * 7, "days_off": [], "daily_limit": 6, "break_minutes": 10,
    }
    add_exam(client, headers, "Math", days=8, difficulty=5)
    client.post("/api/planner/plan", headers=headers, json={})

    saved = client.put("/api/planner/availability", headers=headers, json={"weekday_hours": [1, 1, 1, 1, 1, 0, 0]})
    assert saved.json()["weekday_hours"] == [1, 1, 1, 1, 1, 0, 0]
    assert client.get("/api/planner/plan", headers=headers).json()["outdated"] is True

    plan = client.post("/api/planner/plan", headers=headers, json={}).json()
    assert all(d["total_hours"] <= 1 for d in plan["days"])
    from datetime import date
    assert all(date.fromisoformat(d["day"]).weekday() < 5 for d in plan["days"])  # nothing at the weekend

    for bad in ([1, 1, 1], [13, 1, 1, 1, 1, 1, 1], [0] * 7):
        assert client.put("/api/planner/availability", headers=headers, json={"weekday_hours": bad}).status_code == 422


def test_days_off_are_skipped_and_can_be_removed(client):
    headers = register(client)
    add_exam(client, headers, "Math", days=3, difficulty=1)
    tomorrow = days_from_today(1).isoformat()
    created = client.post("/api/planner/days-off", headers=headers, json={"day": tomorrow, "reason": " Family  trip "})
    assert created.status_code == 201 and created.json()["reason"] == "Family trip"
    assert client.post("/api/planner/days-off", headers=headers, json={"day": tomorrow}).status_code == 409
    assert client.post("/api/planner/days-off", headers=headers, json={"day": days_from_today(-2).isoformat()}).status_code == 422

    plan = client.post("/api/planner/plan", headers=headers, json={}).json()
    assert tomorrow not in [d["day"] for d in plan["days"]]
    assert plan["days_off"] == [tomorrow]

    assert client.delete(f"/api/planner/days-off/{created.json()['id']}", headers=headers).status_code == 204
    assert client.get("/api/planner/plan", headers=headers).json()["outdated"] is True
    other = register(client, "other@example.com")
    assert client.delete(f"/api/planner/days-off/{created.json()['id']}", headers=other).status_code == 404


# --- Calendar export and statistics -------------------------------------------------------------

def test_calendar_export(client):
    headers = register(client)
    add_exam(client, headers, "Math", days=2, difficulty=1)
    client.post("/api/planner/plan", headers=headers, json={})
    response = client.get("/api/planner/calendar.ics", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/calendar")
    assert "attachment" in response.headers["content-disposition"]
    assert "SUMMARY:Exam: Math" in response.text and "SUMMARY:Study Math (" in response.text
    assert client.get("/api/planner/calendar.ics").status_code == 401


def test_statistics(client):
    headers = register(client)
    add_exam(client, headers, "Math", days=4, difficulty=2)  # 6 h
    plan = client.post("/api/planner/plan", headers=headers, json={"daily_hours": 2}).json()
    today_task = plan["days"][0]["tasks"][0]
    client.patch(f"/api/planner/tasks/{today_task['id']}", headers=headers, json={"done": True})

    stats = client.get("/api/planner/stats", headers=headers).json()
    assert stats["streak_days"] == 1
    assert stats["done_hours_total"] == stats["done_hours_last_7_days"] == 2
    assert stats["sessions_done"] == 1 and stats["sessions_missed"] == 0
    assert len(stats["daily"]) == 14
    today_row = next(d for d in stats["daily"] if d["day"] == days_from_today(0).isoformat())
    assert today_row == {"day": days_from_today(0).isoformat(), "planned_hours": 2, "done_hours": 2}
    assert stats["exams"][0]["readiness_percent"] == 33  # 2 of 6 hours
