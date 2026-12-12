"""Step 2 of matching: the weighted relevance score."""
import pytest

from backend.matching import HashedSemanticSimilarity, score_relevance

STUDENT = {"major": "Robotics", "skills": ["Python", "ROS2", "Computer Vision"], "interests": ["robotics", "autonomous systems"],
           "preferred_opportunity_types": ["Research Internship"], "preferred_locations": ["Germany"], "remote_preference": False}
ROBOTICS = {"required_skills": ["Python", "ROS2"], "preferred_skills": ["Computer Vision", "C++"], "fields": ["Robotics", "Engineering"],
            "keywords": ["autonomous systems"], "opportunity_type": "Research Internship", "location": "Munich, Germany", "remote": False}
FINANCE = {"required_skills": ["Accounting", "Excel"], "preferred_skills": ["Financial reporting"], "fields": ["Finance", "Accounting"],
           "keywords": ["audit"], "opportunity_type": "Internship", "location": "New York, USA", "remote": False}


def test_relevant_opportunity_ranks_far_above_an_unrelated_one():
    relevant, unrelated = score_relevance(STUDENT, ROBOTICS), score_relevance(STUDENT, FINANCE)
    assert relevant["overall_score"] >= unrelated["overall_score"] + 40
    assert "Python" in relevant["matched_characteristics"]
    assert "C++" in relevant["missing_preferred_characteristics"]


def test_every_component_is_explained_and_weights_sum_to_one():
    result = score_relevance(STUDENT, ROBOTICS)
    assert len(result["components"]) == 7
    assert sum(c["weight"] for c in result["components"]) == pytest.approx(1.0)
    assert all(c["explanation"] for c in result["components"])


def test_weights_must_sum_to_one():
    with pytest.raises(ValueError):
        score_relevance(STUDENT, ROBOTICS, weights={"skill_overlap": 0.5})


def test_similarity_uses_synonyms_and_shared_words():
    similarity = HashedSemanticSimilarity()
    assert similarity.similarity(["AI"], ["Artificial Intelligence"]) == pytest.approx(1.0)
    assert similarity.similarity(["Machine Learning"], ["Deep Learning"]) > 0
    assert similarity.similarity(["Python"], ["Accounting"]) < 0.2


def test_preferred_type_matches_related_types():
    student = {**STUDENT, "preferred_opportunity_types": ["Internships"]}
    component = {c["name"]: c["score"] for c in score_relevance(student, ROBOTICS)["components"]}
    assert component["opportunity_type"] == 100.0
