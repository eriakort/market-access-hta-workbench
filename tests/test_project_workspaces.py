import json
import pytest

from ma.project_workspaces import (
    DELIVERABLES, MIN_DELIVERABLE_CHARS, RUBRIC, completion_report,
    empty_workspace, export_workspace, project_id, rubric_average,
    validate_workspace,
)


PROJECT = "1. Replicate & Critique a Published Obesity CEA"


def complete_workspace():
    workspace = empty_workspace(PROJECT)
    for key, _, _ in DELIVERABLES:
        workspace["deliverables"][key] = (f"Evidence-backed draft for {key}. " * 4)
    workspace["rubric"] = {key: 3 for key in RUBRIC}
    return workspace


def test_empty_workspace_has_all_twelve_deliverables():
    workspace = empty_workspace(PROJECT)
    assert len(workspace["deliverables"]) == 12
    assert completion_report(workspace)["completed_count"] == 0
    assert len(completion_report(workspace)["missing"]) == 12


def test_completion_requires_substantive_draft_for_every_deliverable():
    workspace = complete_workspace()
    assert completion_report(workspace)["complete"] is True
    assert completion_report(workspace)["completed_count"] == 12
    workspace["deliverables"][DELIVERABLES[-1][0]] = "too short"
    assert completion_report(workspace)["complete"] is False


def test_export_import_round_trip_preserves_work_products_and_rubric():
    original = complete_workspace()
    restored = validate_workspace(json.loads(export_workspace(original)), expected_project=PROJECT)
    assert restored["deliverables"] == original["deliverables"]
    assert restored["rubric"] == original["rubric"]
    assert rubric_average(restored) == pytest.approx(3.0)


def test_import_rejects_wrong_project_and_bad_version():
    with pytest.raises(ValueError, match="different project"):
        validate_workspace(complete_workspace(), expected_project="5. Model Audit")
    with pytest.raises(ValueError, match="version"):
        validate_workspace({"version": 99, "project_name": PROJECT})


def test_import_drops_unknown_fields_and_invalid_ratings():
    data = complete_workspace()
    data["unexpected"] = "ignore me"
    data["rubric"]["decision_quality"] = 9
    restored = validate_workspace(data)
    assert "unexpected" not in restored
    assert "decision_quality" not in restored["rubric"]


def test_project_id_is_stable_and_rejects_empty_name():
    assert project_id(PROJECT) == project_id(PROJECT)
    with pytest.raises(ValueError):
        project_id("!!!")


def test_rubric_average_requires_all_four_domains():
    workspace = empty_workspace(PROJECT)
    workspace["rubric"] = {"decision_quality": 4}
    assert rubric_average(workspace) is None
    workspace["rubric"] = {key: 4 for key in RUBRIC}
    assert rubric_average(workspace) == pytest.approx(4.0)


def test_minimum_length_is_a_drafting_gate_not_score():
    workspace = empty_workspace(PROJECT)
    key = DELIVERABLES[0][0]
    workspace["deliverables"][key] = "x" * (MIN_DELIVERABLE_CHARS - 1)
    assert completion_report(workspace)["complete"] is False
    workspace["deliverables"][key] = "x" * MIN_DELIVERABLE_CHARS
    assert completion_report(workspace)["completed_count"] == 1
