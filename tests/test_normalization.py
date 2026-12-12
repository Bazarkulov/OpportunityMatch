"""Turning raw postings into structured rows."""
import pytest

from backend.normalization import RELATED_FIELDS, RawOpportunity, is_student_opportunity, normalize


def raw(text, title="Research Intern", organization="Public Lab", **kwargs):
    return RawOpportunity("1", title, organization, "test", "https://example.edu/1", kwargs.pop("location", None), text, **kwargs)


def test_only_explicit_information_is_extracted():
    result = normalize(raw("<p>Open to undergraduate students. Requirements: experience with Python and Computer Vision. "
                           "Minimum GPA: 3.2/4.0. Paid stipend.</p>", location="Berlin, Germany"))
    assert result["degree_requirements"] == ["Bachelor's"]
    assert result["minimum_gpa"] == 3.2
    assert result["funding_status"] == "Paid"
    assert "Python" in result["required_skills"]
    assert result["nationality_restrictions"] is None
    assert result["language_requirements"] is None


def test_absent_requirements_stay_unknown():
    result = normalize(raw("Learn with our team", title="Student Fellowship"))
    assert result["minimum_gpa"] is None
    assert result["degree_requirements"] is None
    assert result["remote"] is None


def test_structured_values_override_text_extraction():
    result = normalize(raw("Nothing useful here.", structured={"minimum_gpa": 3.5, "gpa_scale": 4.0, "nationality_restrictions": ["Japan"]}))
    assert result["minimum_gpa"] == 3.5
    assert result["nationality_restrictions"] == ["Japan"]


def test_unknown_structured_field_is_rejected():
    with pytest.raises(ValueError):
        normalize(raw("text", structured={"salary": 100}))


# Bug fix: experienced-hire postings passed the student filter because of single words in their descriptions.
@pytest.mark.parametrize("title,text", [
    ("Account Executive, SMB", "Exposure to a structured sales program (internship, bootcamp, or previous SDR experience)"),
    ("Data Engineer", "Industry internship experience applying data science to product problems"),
    ("Senior Thermal Analyst", "You will work closely with design engineers and fellow analysts."),
    ("Mechanical Engineer", "3+ years in mechanical design (internships and significant student project experience qualify)"),
    ("Test Pilot", "Military or civilian flight test experience, or test pilot school graduate"),
    ("Backend Engineer", "New grads and experienced engineers are welcome to apply."),
    ("Dean of Students", "Lead our student programs."),
    ("Campus Recruiter", "Hire interns and new graduates."),
])
def test_experienced_roles_are_not_student_opportunities(title, text):
    assert not is_student_opportunity(title, text)


@pytest.mark.parametrize("title,text", [
    ("Software Engineering Intern", ""),
    ("Data Scientist, Core Data - PhD (2026)", ""),
    ("Research Assistant", ""),
    ("Analyst, Early Career", ""),
    ("Senior Manager Intern Program", ""),
    ("Analyst", "Candidates must be currently pursuing a bachelor's degree in economics."),
])
def test_student_roles_are_kept(title, text):
    assert is_student_opportunity(title, text)


# Bug fix: every Figma posting listed "Figma" as a skill because the company names itself.
def test_employer_name_is_not_extracted_as_a_skill():
    result = normalize(raw("<p>Figma helps teams design. Requirements: experience with Python and SQL.</p>", organization="Figma"))
    assert "Figma" not in (result["keywords"] or [])
    assert "Figma" not in (result["required_skills"] or [])
    assert {"Python", "SQL"} <= set(result["required_skills"])


def test_tool_named_by_another_employer_is_still_a_skill():
    assert normalize(raw("<p>Requirements: experience with Figma.</p>"))["required_skills"] == ["Figma"]


# Bug fix: "...or related field" was ignored, so any unlisted major became a hard rejection.
@pytest.mark.parametrize("wording", [
    "Currently pursuing a degree in Mechanical Engineering, Physics, or related field.",
    "Candidates must be enrolled in a degree program in mechanical engineering, physics, or other related engineering discipline.",
])
def test_related_field_wording_is_recorded(wording):
    assert normalize(raw(f"<p>{wording}</p>"))["major_requirements"] == ["Engineering", "Physics", RELATED_FIELDS]


def test_strict_major_list_has_no_related_fields_marker():
    assert normalize(raw("<p>Currently pursuing a degree in Physics.</p>"))["major_requirements"] == ["Physics"]
