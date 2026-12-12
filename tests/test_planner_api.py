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
