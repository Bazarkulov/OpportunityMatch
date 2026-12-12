"""Step 2 of matching: how well does an opportunity fit the student? (0-100 relevance score)

    score = 100 * sum(weight_i * component_i), each component between 0 and 1

The text-similarity components use feature hashing + cosine similarity: both sides are turned into
512-dimension word-count vectors (single words and word pairs, after expanding a few abbreviations)
and compared by angle. It measures shared words, not meaning. `SimilarityProvider` is the extension
point for a real embedding model.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from functools import lru_cache
from typing import Any, Protocol

DEFAULT_WEIGHTS = {
    "skill_overlap": 0.20,   # share of the listing's skills the student lists exactly
    "skill_semantic": 0.15,  # text similarity between skill lists
    "major_field": 0.20,     # text similarity between major and the listing's fields
    "interest_topic": 0.20,  # text similarity between interests and fields + keywords
    "opportunity_type": 0.10,
    "location": 0.10,
    "remote": 0.05,
}
SYNONYMS = {
    "ai": "artificial intelligence", "ml": "machine learning", "cv": "computer vision", "cs": "computer science",
    "software engineering": "computer science", "data analytics": "data analysis", "ux": "user experience",
}
VECTOR_DIMENSIONS = 512


def _get(value: Any, name: str, default: Any = None) -> Any:
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


def _values(value: Any, name: str) -> list[str]:
    return list(_get(value, name) or [])


def _singular(value: str) -> str:
    return value[:-1] if value.endswith("s") else value


class SimilarityProvider(Protocol):
    def similarity(self, left: list[str], right: list[str]) -> float: ...


@lru_cache(maxsize=50_000)
def _bucket(feature: str) -> int:
    return int(hashlib.sha256(feature.encode()).hexdigest()[:8], 16) % VECTOR_DIMENSIONS


class HashedSemanticSimilarity:
    """Offline text vectors with synonym expansion and cosine similarity."""

    def _vector(self, values: list[str]) -> Counter[int]:
        vector: Counter[int] = Counter()
        for value in values:
            text = SYNONYMS.get(_norm(value), _norm(value))
            words = re.findall(r"[a-z0-9+#]+", text)
            pairs = [f"{a}_{b}" for a, b in zip(words, words[1:])]
            for feature in words + pairs:
                vector[_bucket(feature)] += 1
        return vector

    def similarity(self, left: list[str], right: list[str]) -> float:
        if not left or not right:
            return 0.0
        a, b = self._vector(left), self._vector(right)
        denominator = math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
        if not denominator:
            return 0.0
        return min(1.0, sum(count * b.get(key, 0) for key, count in a.items()) / denominator)


def _type_matches(opportunity_type: str | None, preferred: list[str]) -> bool:
    """'Internship' also matches 'Research Internship'; plural and case are ignored."""
    if not opportunity_type:
        return False
    target = _singular(_norm(opportunity_type))
    return any(p and (p in target or target in p) for p in (_singular(_norm(x)) for x in preferred))


def score_relevance(student: Any, opportunity: Any, similarity: SimilarityProvider | None = None,
                    weights: dict[str, float] | None = None) -> dict[str, Any]:
    similarity = similarity or HashedSemanticSimilarity()
    weights = weights or DEFAULT_WEIGHTS
    if not math.isclose(sum(weights.values()), 1.0):
        raise ValueError("Matching weights must sum to 1.0")

    # Skills
    skills = _values(student, "skills")
    preferred_skills = _values(opportunity, "preferred_skills")
    target_skills = _values(opportunity, "required_skills") + preferred_skills
    student_skills = {_norm(x) for x in skills}
    exact = [x for x in target_skills if _norm(x) in student_skills]
    exact_ratio = len({_norm(x) for x in exact}) / len({_norm(x) for x in target_skills}) if target_skills else 0.0

    # Major, interests and topics
    fields = _values(opportunity, "fields") or [x for x in _values(opportunity, "major_requirements") if x != "Related fields"]
    major = _get(student, "major") or ""
    interests = _values(student, "interests")
    topics = fields + _values(opportunity, "keywords")
    major_similarity = similarity.similarity([major], fields)

    # Preferences
    opportunity_type = _get(opportunity, "opportunity_type")
    type_score = 1.0 if _type_matches(opportunity_type, _values(student, "preferred_opportunity_types")) else 0.0
    location = _norm(_get(opportunity, "location") or "")
    preferred_locations = [_norm(x) for x in _values(student, "preferred_locations") if _norm(x) != "remote"]
    location_score = 1.0 if location and any(p in location or location in p for p in preferred_locations) else 0.0
    remote, remote_preference = _get(opportunity, "remote"), _get(student, "remote_preference")
    remote_score = 1.0 if remote_preference is None or remote is None or remote == remote_preference or (remote_preference and remote) else 0.0

    raw = {
        "skill_overlap": exact_ratio,
        "skill_semantic": similarity.similarity(skills, target_skills),
        "major_field": major_similarity,
        "interest_topic": similarity.similarity(interests, topics),
        "opportunity_type": type_score,
        "location": location_score,
        "remote": remote_score,
    }
    explanations = {
        "skill_overlap": f"Exact skill matches: {exact or ['none']}.",
        "skill_semantic": "Text similarity between your skills and the skills the listing mentions.",
        "major_field": f"Similarity between major '{major or 'not provided'}' and fields {fields or ['unknown']}.",
        "interest_topic": f"Similarity between your interests and topics {topics or ['unknown']}.",
        "opportunity_type": f"Type '{opportunity_type or 'unknown'}' {'matches' if type_score else 'does not match'} your preferences.",
        "location": f"Location '{_get(opportunity, 'location') or 'unknown'}' {'matches' if location_score else 'does not match'} your preferences.",
        "remote": "Remote status fits your preference, or one side is unknown." if remote_score else "Remote status conflicts with your preference.",
    }
    components = [
        {"name": name, "score": round(raw[name] * 100, 1), "weight": weight, "explanation": explanations[name]}
        for name, weight in weights.items()
    ]
    overall = round(sum(raw[name] * weight for name, weight in weights.items()) * 100, 1)
    matched = list(dict.fromkeys(
        exact
        + ([major] if major and major_similarity >= 0.6 else [])
        + [x for x in interests if similarity.similarity([x], topics) >= 0.6]
    ))
    return {
        "overall_score": overall,
        "components": components,
        "matched_characteristics": matched,
        "missing_preferred_characteristics": [x for x in preferred_skills if _norm(x) not in student_skills],
        "explanation": f"{overall:.0f}% match based on weighted skills, field, interests, type, location, and remote preference.",
    }
