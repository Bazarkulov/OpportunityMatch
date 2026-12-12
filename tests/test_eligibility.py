"""Step 1 of matching: rule-based eligibility."""
import pytest

from backend.eligibility import canonical_degree, canonical_major, evaluate_eligibility


def student(**overrides):
    value = {"degree_level": "Bachelor's", "major": "Robotics", "nationality": "Kazakhstan", "gpa": 3.6, "gpa_scale": 4.0,
             "languages": {"English": "Professional Fluency"}}
    return {**value, **overrides}


def opportunity(**overrides):
    value = {"degree_requirements": ["Bachelor's"], "major_requirements": ["Robotics"], "nationality_restrictions": ["any"],
             "excluded_nationalities": None, "minimum_gpa": 3.0, "gpa_scale": 4.0, "language_requirements": {"English": "Conversational"}}
    return {**value, **overrides}


def test_all_published_rules_pass():
    result = evaluate_eligibility(student(), opportunity())
    assert result["status"] == "eligible"
    assert not result["failed"] and not result["unknown"]


def test_a_failed_rule_makes_the_student_ineligible():
    result = evaluate_eligibility(student(gpa=2.5), opportunity())
    assert result["status"] == "ineligible"
    assert any("below" in reason for reason in result["failed"])


def test_unpublished_requirements_are_uncertain_not_failed():
    unpublished = dict.fromkeys(["degree_requirements", "major_requirements", "nationality_restrictions", "minimum_gpa", "language_requirements"])
    result = evaluate_eligibility(student(), opportunity(**unpublished))
    assert result["status"] == "uncertain"
    assert not result["failed"]
    assert len(result["unknown"]) == 5


def test_gpa_is_compared_as_a_percentage_of_its_scale():
    assert evaluate_eligibility(student(gpa=4.0, gpa_scale=4.5), opportunity(minimum_gpa=3.5))["status"] == "eligible"   # 88.9% >= 87.5%
    assert evaluate_eligibility(student(gpa=3.9, gpa_scale=4.5), opportunity(minimum_gpa=3.5))["status"] == "ineligible"  # 86.7% < 87.5%


def test_missing_required_language_fails():
    result = evaluate_eligibility(student(languages={}), opportunity())
    assert result["status"] == "ineligible"
    assert any("English" in reason for reason in result["failed"])


def test_language_level_below_requirement_fails():
    result = evaluate_eligibility(student(languages={"English": "Basic"}), opportunity())
    assert result["status"] == "ineligible"


# Bug fix: degree and major were compared as exact text, so "Bachelor" or "CS" silently hid listings.
@pytest.mark.parametrize("typed", ["Bachelor's", "Bachelor", "bachelors", "BS", "B.Sc.", "Undergraduate", "bachelor's degree"])
def test_common_degree_spellings_are_accepted(typed):
    assert evaluate_eligibility(student(degree_level=typed), opportunity())["status"] == "eligible"


def test_degree_spellings_map_to_the_same_level():
    assert canonical_degree("MSc") == canonical_degree("Masters") == "Master's"
    assert canonical_degree("Ph.D.") == canonical_degree("doctorate") == "Doctoral"


def test_wrong_known_degree_still_fails():
    assert evaluate_eligibility(student(degree_level="PhD"), opportunity())["status"] == "ineligible"


def test_unrecognized_degree_is_uncertain_not_failed():
    result = evaluate_eligibility(student(degree_level="Associate"), opportunity())
    assert result["status"] == "uncertain" and not result["failed"]


@pytest.mark.parametrize("typed", ["Computer Science", "computer science", "CS", "Software Engineering"])
def test_common_major_spellings_are_accepted(typed):
    assert canonical_major(typed) == "Computer Science"
    assert evaluate_eligibility(student(major=typed), opportunity(major_requirements=["Computer Science"]))["status"] == "eligible"


def test_specific_engineering_major_meets_broad_engineering_requirement():
    result = evaluate_eligibility(student(major="Mechanical Engineering"), opportunity(major_requirements=["Engineering", "Physics"]))
    assert result["status"] == "eligible"


def test_known_unlisted_major_fails_when_related_fields_are_not_accepted():
    result = evaluate_eligibility(student(major="Economics"), opportunity(major_requirements=["Computer Science"]))
    assert result["status"] == "ineligible"


def test_unlisted_major_is_uncertain_when_related_fields_are_accepted():
    result = evaluate_eligibility(student(major="Economics"), opportunity(major_requirements=["Computer Science", "Related fields"]))
    assert result["status"] == "uncertain"
    assert any("related fields" in reason for reason in result["unknown"])


def test_unrecognized_major_is_uncertain_not_failed():
    result = evaluate_eligibility(student(major="Aerospace Systems"), opportunity(major_requirements=["Computer Science"]))
    assert result["status"] == "uncertain" and not result["failed"]


# Nationality rules used by the curated scholarships.
def test_nationality_must_be_in_the_allowed_list():
    central_asia = opportunity(nationality_restrictions=["Kazakhstan", "Uzbekistan"])
    assert evaluate_eligibility(student(nationality="Kazakhstan"), central_asia)["status"] == "eligible"
    assert evaluate_eligibility(student(nationality="Kazakhstani"), central_asia)["status"] == "eligible"  # demonym
    assert evaluate_eligibility(student(nationality="Germany"), central_asia)["status"] == "ineligible"


def test_excluded_nationality_fails():
    international_only = opportunity(nationality_restrictions=None, excluded_nationalities=["South Korea"])
    assert evaluate_eligibility(student(nationality="Republic of Korea"), international_only)["status"] == "ineligible"
    assert evaluate_eligibility(student(nationality="Kazakhstan"), international_only)["status"] == "eligible"


def test_missing_nationality_is_uncertain_when_a_rule_exists():
    result = evaluate_eligibility(student(nationality=None), opportunity(nationality_restrictions=["Kazakhstan"]))
    assert result["status"] == "uncertain"
