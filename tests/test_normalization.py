from backend.normalization import RawOpportunity, normalize
def test_normalization_extracts_only_explicit_information():
    raw=RawOpportunity("42","Robotics Research Internship","Public Lab","test","https://example.edu/42","Berlin, Germany","<p>Open to undergraduate students. Requirements: experience with Python and Computer Vision. Minimum GPA: 3.2/4.0. Paid stipend.</p>"); result=normalize(raw)
    assert result["degree_requirements"]==["Bachelor's"]; assert result["minimum_gpa"]==3.2; assert result["funding_status"]=="Paid"; assert "Python" in result["required_skills"]; assert result["nationality_restrictions"] is None; assert result["language_requirements"] is None
def test_absent_requirements_remain_unknown():
    result=normalize(RawOpportunity("1","Student Fellowship","Public Lab","test","https://example.edu/1",None,"Learn with our team")); assert result["minimum_gpa"] is None; assert result["degree_requirements"] is None; assert result["remote"] is None


# Bug: experienced-hire postings passed the student filter because of single words in their descriptions.
import pytest
from backend.normalization import RELATED_FIELDS, is_student_opportunity

@pytest.mark.parametrize("title,text", [
    ("Account Executive, SMB", "Exposure to a structured sales or outbound program (internship, bootcamp, or previous SDR experience)"),
    ("Data Engineer", "Industry internship experience applying data science to product problems"),
    ("Senior Thermal Analyst", "You will work closely with design engineers and fellow analysts."),
    ("Mechanical Engineer", "3+ years in mechanical design (internships and significant student project experience qualify)"),
    ("Test Pilot", "Military or civilian flight test experience, or test pilot school graduate"),
])
def test_experienced_roles_are_not_student_opportunities(title, text):
    assert not is_student_opportunity(title, text)

@pytest.mark.parametrize("title,text", [
    ("Software Engineering Intern", ""),
    ("Data Scientist, Core Data - PhD (2026)", ""),
    ("Research Assistant", ""),
    ("Analyst", "Candidates must be currently pursuing a bachelor's degree in economics."),
    ("Associate Engineer", "This role is open to recent graduates."),
])
def test_student_roles_are_kept(title, text):
    assert is_student_opportunity(title, text)

# Bug: every Figma posting listed "Figma" as a required skill because the company names itself.
def test_employer_name_is_not_extracted_as_a_skill():
    raw = RawOpportunity("7", "Data Science Intern", "Figma", "test", "https://example.com/7", "Remote",
                         "<p>Figma helps teams design. Requirements: experience with Python and SQL.</p>")
    result = normalize(raw)
    assert "Figma" not in (result["keywords"] or [])
    assert "Figma" not in (result["required_skills"] or [])
    assert {"Python", "SQL"} <= set(result["required_skills"])

def test_tool_named_by_another_employer_is_still_a_skill():
    raw = RawOpportunity("8", "Design Intern", "Public Lab", "test", "https://example.edu/8", None,
                         "<p>Requirements: experience with Figma.</p>")
    assert normalize(raw)["required_skills"] == ["Figma"]

# Bug: "...or related field" was ignored, so any unlisted major became a hard rejection.
@pytest.mark.parametrize("wording", [
    "Currently pursuing a degree in Mechanical Engineering, Physics, or related field.",
    # Real Hermeus wording that the first version of this fix missed.
    "Candidates must be enrolled in a degree program in mechanical engineering, physics, or other related engineering discipline.",
])
def test_related_field_wording_is_recorded(wording):
    raw = RawOpportunity("9", "Engineering Intern", "Public Lab", "test", "https://example.edu/9", None, f"<p>{wording}</p>")
    assert normalize(raw)["major_requirements"] == ["Engineering", "Physics", RELATED_FIELDS]

def test_strict_major_list_has_no_related_fields_marker():
    raw = RawOpportunity("10", "Engineering Intern", "Public Lab", "test", "https://example.edu/10", None,
                         "<p>Currently pursuing a degree in Physics.</p>")
    assert normalize(raw)["major_requirements"] == ["Physics"]
