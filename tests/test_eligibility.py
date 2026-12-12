from backend.eligibility import evaluate_eligibility
def student(**overrides):
    value={"degree_level":"Bachelor's","major":"Robotics","nationality":"Kazakhstani","gpa":3.6,"gpa_scale":4.0,"languages":{"English":"Professional Fluency"}}; value.update(overrides); return value
def opportunity(**overrides):
    value={"degree_requirements":["Bachelor's"],"major_requirements":["Robotics"],"nationality_restrictions":["any"],"minimum_gpa":3.0,"gpa_scale":4.0,"language_requirements":{"English":"Conversational"}}; value.update(overrides); return value
def test_all_explicit_rules_pass():
    result=evaluate_eligibility(student(),opportunity()); assert result["status"]=="eligible"; assert not result["failed"]; assert not result["unknown"]
def test_explicit_failure_is_ineligible():
    result=evaluate_eligibility(student(gpa=2.5),opportunity()); assert result["status"]=="ineligible"; assert any("below" in x for x in result["failed"])
def test_omitted_requirements_are_uncertain_not_failed():
    result=evaluate_eligibility(student(),opportunity(degree_requirements=None,major_requirements=None,nationality_restrictions=None,minimum_gpa=None,language_requirements=None)); assert result["status"]=="uncertain"; assert not result["failed"]; assert len(result["unknown"])==5
def test_missing_required_language_fails():
    result=evaluate_eligibility(student(languages={}),opportunity()); assert result["status"]=="ineligible"; assert any("English" in x for x in result["failed"])


# Bug: degree and major were compared by exact text, so "Bachelor" or "CS" silently hid listings.
import pytest
from backend.eligibility import canonical_degree, canonical_major

@pytest.mark.parametrize("typed", ["Bachelor's", "Bachelor", "bachelors", "BS", "B.Sc.", "Undergraduate", "bachelor's degree"])
def test_common_degree_spellings_are_accepted(typed):
    result = evaluate_eligibility(student(degree_level=typed), opportunity())
    assert result["status"] == "eligible", result

def test_degree_spellings_map_to_the_same_level():
    assert canonical_degree("MSc") == canonical_degree("Masters") == "Master's"
    assert canonical_degree("Ph.D.") == canonical_degree("doctorate") == "Doctoral"

def test_wrong_known_degree_still_fails():
    result = evaluate_eligibility(student(degree_level="PhD"), opportunity())
    assert result["status"] == "ineligible"

def test_unrecognized_degree_is_uncertain_not_failed():
    result = evaluate_eligibility(student(degree_level="Associate"), opportunity())
    assert result["status"] == "uncertain"
    assert not result["failed"]

@pytest.mark.parametrize("typed", ["Computer Science", "computer science", "CS", "Software Engineering"])
def test_common_major_spellings_are_accepted(typed):
    result = evaluate_eligibility(student(major=typed), opportunity(major_requirements=["Computer Science"]))
    assert result["status"] == "eligible", result
    assert canonical_major(typed) == "Computer Science"

def test_specific_engineering_major_meets_broad_engineering_requirement():
    result = evaluate_eligibility(student(major="Mechanical Engineering"), opportunity(major_requirements=["Engineering", "Physics"]))
    assert result["status"] == "eligible", result

def test_known_unlisted_major_fails_when_no_related_fields_are_accepted():
    result = evaluate_eligibility(student(major="Economics"), opportunity(major_requirements=["Computer Science"]))
    assert result["status"] == "ineligible"

def test_unlisted_major_is_uncertain_when_listing_accepts_related_fields():
    result = evaluate_eligibility(student(major="Economics"), opportunity(major_requirements=["Computer Science", "Related fields"]))
    assert result["status"] == "uncertain"
    assert any("related fields" in reason for reason in result["unknown"])

def test_unrecognized_major_is_uncertain_not_failed():
    result = evaluate_eligibility(student(major="Aerospace Systems"), opportunity(major_requirements=["Computer Science"]))
    assert result["status"] == "uncertain"
    assert not result["failed"]
