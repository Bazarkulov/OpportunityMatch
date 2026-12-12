"""Checks the structure of data/curated_opportunities.json:  python -m backend.validation

In the eligibility section, null means "not published" (eligibility becomes uncertain) and an
empty list means "no restriction".
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from backend.eligibility import PROFICIENCY_LEVELS

NULLABLE_LIST = (list, type(None))
ROOT_FIELDS = {
    "id": str, "title": str, "organization": str, "opportunity_type": str, "description": str,
    "location": str, "remote": bool, "deadline": (str, type(None)), "source_url": str,
    "funding": (str, type(None)), "sample": bool, "eligibility": dict, "matching": dict,
}
ELIGIBILITY_FIELDS = {
    "degree_levels": NULLABLE_LIST, "accepted_majors": NULLABLE_LIST, "nationalities": NULLABLE_LIST,
    "excluded_nationalities": NULLABLE_LIST, "minimum_gpa": (int, float, type(None)), "language_requirements": (dict, type(None)),
}
MATCHING_FIELDS = {name: list for name in ("required_skills", "preferred_skills", "fields", "keywords")}
DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data" / "curated_opportunities.json"


def _check_fields(value: dict[str, Any], fields: dict[str, Any], path: str, errors: list[str]) -> None:
    for name in sorted(fields.keys() - value.keys()):
        errors.append(f"{path}: missing field '{name}'")
    for name in sorted(value.keys() - fields.keys()):
        errors.append(f"{path}: unexpected field '{name}'")
    for name, expected in fields.items():
        if name in value and not isinstance(value[name], expected):
            errors.append(f"{path}.{name}: wrong type")


def _strings_only(values: Any) -> bool:
    return values is None or all(isinstance(x, str) for x in values)


def validate_opportunities(opportunities: Any) -> list[str]:
    """Return a list of problems; an empty list means the data is valid."""
    if not isinstance(opportunities, list):
        return ["root: expected an array"]
    errors: list[str] = []
    ids: set[str] = set()
    for index, record in enumerate(opportunities):
        path = f"root[{index}]"
        if not isinstance(record, dict):
            errors.append(f"{path}: expected an object")
            continue
        _check_fields(record, ROOT_FIELDS, path, errors)

        record_id = record.get("id")
        if isinstance(record_id, str):
            if not record_id:
                errors.append(f"{path}.id: must not be empty")
            if record_id in ids:
                errors.append(f"{path}.id: duplicate '{record_id}'")
            ids.add(record_id)
        for name in ("title", "organization", "opportunity_type", "location", "description"):
            if isinstance(record.get(name), str) and not record[name].strip():
                errors.append(f"{path}.{name}: must not be empty")
        if isinstance(record.get("source_url"), str) and not record["source_url"].startswith(("https://", "http://")):
            errors.append(f"{path}.source_url: expected an http(s) URL")
        if isinstance(record.get("deadline"), str):
            try:
                date.fromisoformat(record["deadline"])
            except ValueError:
                errors.append(f"{path}.deadline: expected YYYY-MM-DD")

        rules = record.get("eligibility")
        if isinstance(rules, dict):
            _check_fields(rules, ELIGIBILITY_FIELDS, f"{path}.eligibility", errors)
            gpa = rules.get("minimum_gpa")
            if isinstance(gpa, (int, float)) and not 0 <= gpa <= 4:
                errors.append(f"{path}.eligibility.minimum_gpa: expected 0 to 4")
            for name in ("degree_levels", "accepted_majors", "nationalities", "excluded_nationalities"):
                if isinstance(rules.get(name), list) and not _strings_only(rules[name]):
                    errors.append(f"{path}.eligibility.{name}: items must be strings")
            languages = rules.get("language_requirements")
            for language, level in (languages.items() if isinstance(languages, dict) else []):
                if not isinstance(level, str) or level.casefold() not in PROFICIENCY_LEVELS:
                    errors.append(f"{path}.eligibility.language_requirements: invalid level for '{language}'")

        matching = record.get("matching")
        if isinstance(matching, dict):
            _check_fields(matching, MATCHING_FIELDS, f"{path}.matching", errors)
            for name in MATCHING_FIELDS:
                if isinstance(matching.get(name), list) and not _strings_only(matching[name]):
                    errors.append(f"{path}.matching.{name}: items must be strings")
    return errors


def main(path: Path = DEFAULT_PATH) -> None:
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON: {exc}") from exc
    errors = validate_opportunities(records)
    if errors:
        raise SystemExit("Validation failed:\n- " + "\n- ".join(errors))
    print(f"Valid: {len(records)} opportunity records")


if __name__ == "__main__":
    main()
