"""Curated scholarships, fellowships and programs from a JSON file (data/curated_opportunities.json).

Job boards almost never publish GPA, nationality or language rules. Curated records state them
explicitly, so they go straight into the database without text extraction. The file is checked
by backend/validation.py first; a single invalid record stops this source with a clear error.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from backend.collectors.base import BaseCollector, CollectorError
from backend.normalization import RawOpportunity
from backend.validation import validate_opportunities


class CuratedCollector(BaseCollector):
    source_name = "curated"

    def __init__(self, path: Path):
        super().__init__()
        self.path = Path(path)

    def collect(self) -> list[RawOpportunity]:
        if not self.path.exists():
            raise CollectorError(f"{self.source_name}: file not found: {self.path}")
        try:
            records = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CollectorError(f"{self.source_name}: invalid JSON: {exc}") from exc
        errors = validate_opportunities(records)
        if errors:
            raise CollectorError(f"{self.source_name}: {len(errors)} problem(s), first: {errors[0]}")
        return [self._to_raw(record) for record in records]

    def _to_raw(self, record: dict) -> RawOpportunity:
        rules, matching = record["eligibility"], record["matching"]
        structured = {
            "opportunity_type": record["opportunity_type"],
            "remote": record["remote"],
            "deadline": date.fromisoformat(record["deadline"]) if record["deadline"] else None,
            "funding_status": record["funding"],
            "sample": record["sample"],
            "degree_requirements": rules["degree_levels"],
            "major_requirements": rules["accepted_majors"],
            "nationality_restrictions": rules["nationalities"],
            "excluded_nationalities": rules["excluded_nationalities"],
            "minimum_gpa": rules["minimum_gpa"],
            "gpa_scale": 4.0 if rules["minimum_gpa"] is not None else None,
            "language_requirements": rules["language_requirements"],
            "required_skills": matching["required_skills"] or None,
            "preferred_skills": matching["preferred_skills"] or None,
            "fields": matching["fields"] or None,
            "keywords": matching["keywords"] or None,
        }
        return RawOpportunity(record["id"], record["title"], record["organization"], self.source_name,
                              record["source_url"], record["location"], record["description"], structured=structured)
