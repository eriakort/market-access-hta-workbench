"""Portable portfolio schema validation and safe restoration helpers."""
from __future__ import annotations

from datetime import date
from typing import Any

PORTFOLIO_SCHEMA_VERSION = 2
ASSESSMENT_FIELDS = {
    "exposure", "demonstration", "mastery_evidence", "rubric",
    "evidence_type", "evidence_reference", "evidence_date", "reviewer_role",
}
TOP_LEVEL_FIELDS = {
    "schema_version", "framework_source", "framework_source_url", "disclaimer",
    "assessment_summary", "competencies", "integrated_evidence_plan",
    "development_targets", "development_roadmap",
}


def validate_portfolio(payload: Any, known_competency_ids: set[str]) -> dict:
    """Validate a portfolio completely before callers mutate session state.

    Version 1 (the original export without schema_version) remains importable.
    Unknown competency IDs and malformed records are rejected, not silently lost.
    """
    errors: list[str] = []
    if not isinstance(payload, dict):
        return {"valid": False, "errors": ["Portfolio must be a JSON object."]}
    unknown_fields = set(payload) - TOP_LEVEL_FIELDS
    if unknown_fields:
        errors.append("Unknown top-level fields: " + ", ".join(sorted(unknown_fields)))
    version = payload.get("schema_version", 1)
    if type(version) is not int or version not in (1, PORTFOLIO_SCHEMA_VERSION):
        errors.append("Unsupported portfolio schema version.")
    competencies = payload.get("competencies", {})
    if not isinstance(competencies, dict):
        errors.append("Competencies must be an object.")
        competencies = {}
    unknown_ids = set(competencies) - known_competency_ids
    if unknown_ids:
        errors.append("Unknown competency IDs: " + ", ".join(sorted(unknown_ids)))
    clean_competencies = {}
    for cid, record in competencies.items():
        if cid not in known_competency_ids:
            continue
        if not isinstance(record, dict):
            errors.append(f"{cid}: assessment must be an object.")
            continue
        extra = set(record) - ASSESSMENT_FIELDS
        if extra:
            errors.append(f"{cid}: unknown assessment fields: " + ", ".join(sorted(extra)))
            continue
        if "exposure" in record and type(record["exposure"]) is not bool:
            errors.append(f"{cid}: exposure must be a boolean.")
        for field in ("demonstration", "mastery_evidence", "evidence_type",
                      "evidence_reference", "evidence_date", "reviewer_role"):
            if field in record and not isinstance(record[field], str):
                errors.append(f"{cid}: {field} must be text.")
        rubric = record.get("rubric", [0, 0, 0, 0, 0])
        if (not isinstance(rubric, list) or len(rubric) != 5
                or any(type(score) is not int or score not in range(5) for score in rubric)):
            errors.append(f"{cid}: rubric must contain five integer scores from 0 to 4.")
        evidence_date = record.get("evidence_date", "")
        if evidence_date:
            try:
                date.fromisoformat(evidence_date)
            except ValueError:
                errors.append(f"{cid}: evidence_date must use YYYY-MM-DD.")
        clean_competencies[cid] = dict(record)
    targets = payload.get("development_targets", {})
    if not isinstance(targets, dict):
        errors.append("Development targets must be an object.")
        targets = {}
    unknown_targets = set(targets) - known_competency_ids
    if unknown_targets:
        errors.append("Unknown target competency IDs: " + ", ".join(sorted(unknown_targets)))
    clean_targets = {}
    for cid, config in targets.items():
        if cid not in known_competency_ids:
            continue
        if not isinstance(config, dict) or set(config) != {"current_level", "target_level"}:
            errors.append(f"{cid}: target must contain current_level and target_level only.")
            continue
        for field, value in config.items():
            if type(value) is not int or value not in range(1, 5):
                errors.append(f"{cid}: {field} must be an integer from 1 to 4.")
        if all(type(config.get(field)) is int and config[field] in range(1, 5)
               for field in ("current_level", "target_level")):
            clean_targets[cid] = dict(config)
    plan = payload.get("integrated_evidence_plan")
    if plan is not None and not isinstance(plan, dict):
        errors.append("Integrated evidence plan must be an object or null.")
    if errors:
        return {"valid": False, "errors": errors}
    return {
        "valid": True, "errors": [],
        "data": {
            "competencies": clean_competencies,
            "development_targets": clean_targets,
            "integrated_evidence_plan": plan,
            "schema_version": PORTFOLIO_SCHEMA_VERSION,
        },
    }
