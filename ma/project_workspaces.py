"""Structured, portable workspaces for the five practical HEOR projects."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import re

WORKSPACE_VERSION = 1
MIN_DELIVERABLE_CHARS = 40
DELIVERABLES = [
    ("decision_problem", "Decision problem and scope", "Define population, intervention, comparator, perspective, time horizon, setting, currency and decision context."),
    ("pico_evidence", "PICO and clinical evidence", "Specify PICO, evidence sources, study designs, treatment effects, key gaps and applicability."),
    ("model_structure", "Conceptual model and pathway", "Describe the model structure, health states or survival areas, events, treatment pathway and rationale."),
    ("assumptions", "Structural assumptions and rationale", "List material structural assumptions, alternatives considered, rationale and likely direction of impact."),
    ("evidence_register", "Parameter and evidence register", "Record parameter, value, unit, source, population, date, transformation, uncertainty and applicability."),
    ("model_implementation", "Model implementation and reproducibility", "Describe model implementation, software/version, inputs, formulas, code/workbook location and reproducibility steps."),
    ("base_case", "Base-case results", "Report total and incremental costs/outcomes, ICER where appropriate, NMB, time horizon and key interpretation."),
    ("uncertainty", "Uncertainty and scenario analysis", "Report DSA, scenario and/or PSA methods, influential assumptions, results and unresolved uncertainty."),
    ("validation", "Model QA and validation log", "Document face validity, internal checks, extreme-value tests, cross-checks, debugging and limitations."),
    ("decision_interpretation", "Decision and affordability interpretation", "Interpret value, affordability, budget impact, equity and implementation implications as relevant."),
    ("recommendation", "Executive recommendation / payer memo", "Write a concise recommendation with conditions, caveats, monitoring needs and evidence gaps."),
    ("defence", "Independent defence and reflection", "Anticipate reviewer objections, defend key choices, identify weaknesses and state what would change your conclusion."),
]

RUBRIC = {
    "decision_quality": "Decision problem, PICO, perspective and scope are explicit and coherent.",
    "evidence_quality": "Material inputs are traceable, applicable, current and transparently uncertain.",
    "technical_quality": "Methods, implementation and calculations are reproducible and validated.",
    "interpretation_quality": "Conclusions follow from results and acknowledge uncertainty, affordability and limitations.",
}


def project_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise ValueError("Project name must contain letters or numbers.")
    return slug[:100]


def empty_workspace(name: str) -> dict:
    return {
        "version": WORKSPACE_VERSION,
        "project_id": project_id(name),
        "project_name": name,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "deliverables": {key: "" for key, _, _ in DELIVERABLES},
        "rubric": {},
        "reviewer_feedback": "",
        "reflection": "",
    }


def validate_workspace(data: object, expected_project: str | None = None) -> dict:
    if not isinstance(data, dict) or data.get("version") != WORKSPACE_VERSION:
        raise ValueError("Unsupported project workspace file or version.")
    name = data.get("project_name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Workspace must include a project name.")
    pid = project_id(name)
    if data.get("project_id") != pid:
        raise ValueError("Workspace project identifier does not match its project name.")
    if expected_project is not None and pid != project_id(expected_project):
        raise ValueError("This workspace belongs to a different project.")
    source_deliverables = data.get("deliverables")
    if not isinstance(source_deliverables, dict):
        raise ValueError("Workspace deliverables must be an object.")
    clean = empty_workspace(name)
    for key, value in source_deliverables.items():
        if key in clean["deliverables"] and isinstance(value, str):
            clean["deliverables"][key] = value[:100_000]
    rubric = data.get("rubric", {})
    if isinstance(rubric, dict):
        for key, value in rubric.items():
            if key in RUBRIC and isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 4:
                clean["rubric"][key] = value
    for field in ("reviewer_feedback", "reflection"):
        value = data.get(field, "")
        if isinstance(value, str):
            clean[field] = value[:50_000]
    clean["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return clean


def completion_report(workspace: dict) -> dict:
    deliverables = workspace.get("deliverables", {})
    missing = [title for key, title, _ in DELIVERABLES
               if len(str(deliverables.get(key, "")).strip()) < MIN_DELIVERABLE_CHARS]
    return {"complete": not missing, "completed_count": len(DELIVERABLES) - len(missing),
            "total_count": len(DELIVERABLES), "missing": missing}


def rubric_average(workspace: dict) -> float | None:
    ratings = workspace.get("rubric", {})
    values = [ratings[key] for key in RUBRIC if key in ratings]
    return sum(values) / len(values) if len(values) == len(RUBRIC) else None


def export_workspace(workspace: dict) -> str:
    clean = validate_workspace(workspace, workspace.get("project_name"))
    return json.dumps(clean, indent=2, ensure_ascii=False)
