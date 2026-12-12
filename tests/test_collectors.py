"""Source adapters, with the network replaced by fixed responses."""
import json

import pytest

from backend.collectors.base import CollectorError
from backend.collectors.curated import CuratedCollector
from backend.collectors.greenhouse import GreenhouseCollector
from backend.collectors.lever import LeverCollector
from backend.validation import DEFAULT_PATH, validate_opportunities


def greenhouse_with(jobs):
    collector = GreenhouseCollector("test")
    collector.get_json = lambda url: {"name": "University Lab"} if "jobs?" not in url else {"jobs": jobs}
    return collector


def test_greenhouse_keeps_only_student_jobs():
    records = greenhouse_with([
        {"id": 1, "title": "Research Intern", "absolute_url": "https://example.edu/1", "location": {"name": "Boston"}, "content": "Undergraduate research"},
        {"id": 2, "title": "Senior Director", "absolute_url": "https://example.edu/2", "location": {"name": "Boston"}, "content": "Executive leadership"},
        {"id": 3, "title": "Account Executive", "absolute_url": "https://example.edu/3", "location": {"name": "Remote"}, "content": "Experience from an internship or bootcamp."},
    ]).collect()
    assert [r.external_id for r in records] == ["1"]


def test_lever_maps_a_public_posting():
    collector = LeverCollector("public-lab")
    collector.get_json = lambda _: [{"id": "abc", "text": "Software Intern", "hostedUrl": "https://jobs.lever.co/public-lab/abc",
                                     "categories": {"location": "Remote"}, "descriptionPlain": "Student internship", "description": "<p>Python</p>", "lists": []}]
    records = collector.collect()
    assert len(records) == 1
    assert records[0].location == "Remote" and records[0].organization == "Public Lab"


def test_bundled_curated_file_is_valid():
    records = json.loads(DEFAULT_PATH.read_text(encoding="utf-8"))
    assert validate_opportunities(records) == []
    assert all(r["sample"] for r in records)


def test_curated_collector_passes_requirements_through(tmp_path):
    records = json.loads(DEFAULT_PATH.read_text(encoding="utf-8"))
    path = tmp_path / "curated.json"
    path.write_text(json.dumps(records[:2]), encoding="utf-8")
    raw = CuratedCollector(path).collect()
    assert len(raw) == 2
    assert raw[0].structured["excluded_nationalities"] == ["South Korea"]
    assert raw[1].structured["nationality_restrictions"][0] == "Kazakhstan"


def test_curated_collector_rejects_invalid_file(tmp_path):
    path = tmp_path / "curated.json"
    path.write_text(json.dumps([{"id": "x", "title": "Missing almost everything"}]), encoding="utf-8")
    with pytest.raises(CollectorError):
        CuratedCollector(path).collect()


def test_validation_reports_problems():
    errors = validate_opportunities([{"id": "a"}, "not an object"])
    assert any("missing field 'title'" in e for e in errors)
    assert any("expected an object" in e for e in errors)
