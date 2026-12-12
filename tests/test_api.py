"""End-to-end API behaviour through FastAPI's test client."""
from tests.helpers import PROFILE, add_opportunity, days_from_today, register


def test_complete_user_workflow(client):
    headers = register(client)
    add_opportunity()
    assert client.get("/api/recommendations", headers=headers).status_code == 409  # no profile yet
    assert client.put("/api/profile", headers=headers, json=PROFILE).status_code == 200

    feed = client.get("/api/recommendations", headers=headers).json()
    assert len(feed) == 1
    assert feed[0]["eligibility"]["status"] == "uncertain"
    opportunity_id = feed[0]["opportunity"]["id"]

    assert client.get(f"/api/opportunities/{opportunity_id}", headers=headers).status_code == 200
    assert client.post(f"/api/saved/{opportunity_id}", headers=headers).status_code == 201
    assert client.post(f"/api/saved/{opportunity_id}", headers=headers).status_code == 201  # saving twice is harmless
    assert len(client.get("/api/saved", headers=headers).json()) == 1
    assert client.delete(f"/api/saved/{opportunity_id}", headers=headers).status_code == 204
    assert client.get("/api/saved", headers=headers).json() == []


def test_user_data_is_scoped_to_the_token(client):
    first = register(client)
    opportunity_id = add_opportunity()
    client.post(f"/api/saved/{opportunity_id}", headers=first)
    second = register(client, "other@example.com")
    assert client.get("/api/saved", headers=second).json() == []


def test_protected_routes_require_a_valid_token(client):
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer forged.token"}).status_code == 401


def test_duplicate_email_and_wrong_password(client):
    register(client)
    assert client.post("/api/auth/register", json={"email": "STUDENT@example.com", "password": "strong-password"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "student@example.com", "password": "wrong-password"}).status_code == 401


def test_profile_rejects_gpa_above_scale(client):
    headers = register(client)
    assert client.put("/api/profile", headers=headers, json={**PROFILE, "gpa": 4.5, "gpa_scale": 4.0}).status_code == 422


def test_unknown_or_malformed_opportunity_id_is_404(client):
    headers = register(client)
    assert client.get("/api/opportunities/not-a-uuid", headers=headers).status_code == 404
    assert client.get("/api/opportunities/00000000-0000-0000-0000-000000000000", headers=headers).status_code == 404
    assert client.post("/api/saved/not-a-uuid", headers=headers).status_code == 404


# Bug fix: ineligible listings used to be dropped without any explanation.
def test_ineligible_listings_are_returned_last_with_reasons_when_requested(client):
    headers = register(client)
    add_opportunity()
    add_opportunity("phd-1", "PhD Research Intern", "Currently pursuing a PhD in Robotics.")
    client.put("/api/profile", headers=headers, json=PROFILE)

    default = client.get("/api/recommendations", headers=headers).json()
    assert [r["opportunity"]["title"] for r in default] == ["Robotics Research Internship"]

    everything = client.get("/api/recommendations?include_ineligible=true", headers=headers).json()
    assert len(everything) == 2
    assert everything[-1]["opportunity"]["title"] == "PhD Research Intern"
    assert everything[-1]["eligibility"]["status"] == "ineligible"
    assert any("Bachelor's" in reason for reason in everything[-1]["eligibility"]["failed"])


# Bug fix: the detail page needed the whole feed and failed without a profile.
def test_single_recommendation_endpoint(client):
    headers = register(client)
    opportunity_id = add_opportunity()
    assert client.get(f"/api/recommendations/{opportunity_id}", headers=headers).status_code == 409
    client.put("/api/profile", headers=headers, json=PROFILE)
    response = client.get(f"/api/recommendations/{opportunity_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["opportunity"]["id"] == opportunity_id


def test_listings_past_their_deadline_are_hidden(client):
    headers = register(client)
    add_opportunity("open", "Open Internship", deadline=days_from_today(5))
    add_opportunity("closed", "Closed Internship", deadline=days_from_today(-1))
    titles = [o["title"] for o in client.get("/api/opportunities", headers=headers).json()]
    assert titles == ["Open Internship"]


def test_dashboard_without_profile(client):
    headers = register(client)
    data = client.get("/api/dashboard", headers=headers).json()
    assert data["profile"]["has_profile"] is False
    assert data["profile"]["percent"] == 0
    assert "Nationality" in data["profile"]["missing_for_eligibility"]
    assert data["closing_soon"] == [] and data["top_matches"] == []


def test_dashboard_counts_deadlines_and_completeness(client):
    headers = register(client)
    eligible_rules = {"degree_requirements": [], "major_requirements": [], "nationality_restrictions": [],
                      "minimum_gpa": 3.0, "gpa_scale": 4.0, "language_requirements": {}}
    add_opportunity("soon", "Closing Soon Scholarship", deadline=days_from_today(3), **eligible_rules)
    add_opportunity("later", "Later Scholarship", deadline=days_from_today(60), **eligible_rules)
    add_opportunity("no-deadline", "Rolling Internship")
    add_opportunity("too-strict", "Strict Fellowship", deadline=days_from_today(4), **{**eligible_rules, "minimum_gpa": 3.9})
    opportunity_id = client.get("/api/opportunities", headers=headers).json()[0]["id"]
    client.post(f"/api/saved/{opportunity_id}", headers=headers)
    client.put("/api/profile", headers=headers, json={**PROFILE, "university": None})

    data = client.get("/api/dashboard", headers=headers).json()
    assert data["counts"] == {"eligible": 2, "uncertain": 1, "ineligible": 1, "saved": 1, "closing_soon": 1}
    assert [r["opportunity"]["title"] for r in data["closing_soon"]] == ["Closing Soon Scholarship"]
    assert data["profile"]["missing"] == ["University"]
    assert data["profile"]["percent"] == 91
    assert len(data["top_matches"]) == 3
