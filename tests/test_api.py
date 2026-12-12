from backend.database import SessionLocal
from backend.models import Opportunity
from backend.normalization import RawOpportunity, normalize
def auth(client):
    response=client.post("/api/auth/register",json={"email":"student@example.com","password":"strong-password"}); assert response.status_code==201; return {"Authorization":f"Bearer {response.json()['access_token']}"}
def seed():
    with SessionLocal() as db: db.add(Opportunity(**normalize(RawOpportunity("live-1","Robotics Research Internship","University Robotics Lab","test-public-api","https://example.edu/jobs/live-1","Munich, Germany","Undergraduate research internship using Python, ROS2 and Computer Vision.")))); db.commit()
def test_complete_authenticated_api_workflow(client):
    headers=auth(client); seed(); assert client.get("/api/recommendations",headers=headers).status_code==409
    profile={"degree_level":"Bachelor's","university":"Example University","major":"Robotics","academic_year":"Third year","nationality":"Kazakhstani","gpa":3.7,"gpa_scale":4.0,"languages":{"English":"Professional Fluency"},"skills":["Python","ROS2","Computer Vision"],"interests":["Robotics"],"preferred_opportunity_types":["Research Internship"],"preferred_locations":["Germany"],"remote_preference":False,"extra_data":{}}
    assert client.put("/api/profile",headers=headers,json=profile).status_code==200
    recommendations=client.get("/api/recommendations",headers=headers); assert recommendations.status_code==200; assert len(recommendations.json())==1; assert recommendations.json()[0]["eligibility"]["status"]=="uncertain"
    opportunity_id=recommendations.json()[0]["opportunity"]["id"]; assert client.get(f"/api/opportunities/{opportunity_id}",headers=headers).status_code==200; assert client.post(f"/api/saved/{opportunity_id}",headers=headers).status_code==201; assert len(client.get("/api/saved",headers=headers).json())==1; assert client.delete(f"/api/saved/{opportunity_id}",headers=headers).status_code==204; assert client.get("/api/saved",headers=headers).json()==[]
def test_user_data_is_scoped(client):
    first=auth(client); seed(); opportunity_id=client.get("/api/opportunities",headers=first).json()[0]["id"]; client.post(f"/api/saved/{opportunity_id}",headers=first)
    response=client.post("/api/auth/register",json={"email":"other@example.com","password":"strong-password"}); second={"Authorization":f"Bearer {response.json()['access_token']}"}; assert client.get("/api/saved",headers=second).json()==[]
def test_protected_routes_require_auth(client): assert client.get("/api/profile").status_code==401


# Bug: ineligible listings were dropped silently and the detail page failed without a profile.
PROFILE = {"degree_level": "Bachelor's", "major": "Robotics", "skills": ["Python"], "interests": [], "preferred_opportunity_types": [], "preferred_locations": [], "languages": {}}

def seed_phd_only():
    raw = RawOpportunity("phd-1", "PhD Research Intern", "University Robotics Lab", "test-public-api", "https://example.edu/jobs/phd-1", "Munich, Germany", "Currently pursuing a PhD in Robotics.")
    with SessionLocal() as db: db.add(Opportunity(**normalize(raw))); db.commit()

def test_ineligible_listings_are_returned_with_reasons_when_requested(client):
    headers = auth(client); seed(); seed_phd_only()
    assert client.put("/api/profile", headers=headers, json=PROFILE).status_code == 200
    default = client.get("/api/recommendations", headers=headers).json()
    assert [x["opportunity"]["title"] for x in default] == ["Robotics Research Internship"]
    everything = client.get("/api/recommendations?include_ineligible=true", headers=headers).json()
    assert len(everything) == 2
    last = everything[-1]
    assert last["opportunity"]["title"] == "PhD Research Intern"
    assert last["eligibility"]["status"] == "ineligible"
    assert any("Bachelor's" in reason for reason in last["eligibility"]["failed"])

def test_single_recommendation_endpoint(client):
    headers = auth(client); seed()
    opportunity_id = client.get("/api/opportunities", headers=headers).json()[0]["id"]
    assert client.get(f"/api/recommendations/{opportunity_id}", headers=headers).status_code == 409
    client.put("/api/profile", headers=headers, json=PROFILE)
    response = client.get(f"/api/recommendations/{opportunity_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["opportunity"]["id"] == opportunity_id
    assert response.json()["eligibility"]["status"] in {"eligible", "uncertain"}
    assert client.get("/api/recommendations/does-not-exist", headers=headers).status_code == 404
