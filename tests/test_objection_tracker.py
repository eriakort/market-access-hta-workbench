from datetime import date

import pytest

from ma.objection_tracker import (
    CommitteeObjection, assess_objections, objections_markdown,
)


def objection(**overrides):
    values = dict(
        objection_id="OBJ-01", topic="Comparator", committee_question="Why is this comparator relevant?",
        impact="Critical", status="In progress", owner="Clinical lead", due_date="2027-01-10",
        response="", evidence_ids="", resolution_note="",
    )
    values.update(overrides)
    return CommitteeObjection(**values)


def test_critical_unresolved_item_blocks_workflow_readiness():
    result = assess_objections([objection()], evidence_ids={"E-01"}, as_of=date(2026, 12, 11))
    assert result.critical_high_unresolved == 1
    assert not result.ready_for_submission


def test_accepted_item_requires_response_resolution_and_evidence_link():
    item = objection(status="Accepted", response="Response submitted.", evidence_ids="E-01",
                     resolution_note="Accepted by committee secretariat.")
    result = assess_objections([item], evidence_ids={"E-01"}, as_of=date(2026, 12, 11))
    assert result.ready_for_submission
    assert result.accepted_count == 1
    assert not result.findings


def test_unknown_evidence_reference_is_blocking():
    result = assess_objections([objection(status="Response drafted", response="See study.",
                                          evidence_ids="E-99")],
                               evidence_ids={"E-01"}, as_of=date(2026, 12, 11))
    assert "unknown-evidence" in {f.code for f in result.findings}
    assert not result.ready_for_submission


def test_overdue_unresolved_response_is_flagged():
    result = assess_objections([objection(due_date="2026-12-01")],
                               evidence_ids={"E-01"}, as_of=date(2026, 12, 11))
    assert result.overdue_count == 1
    assert "overdue" in {f.code for f in result.findings}


def test_drafted_response_without_evidence_link_is_flagged():
    result = assess_objections([objection(impact="Moderate", status="Response drafted", response="We will provide analysis.")],
                               evidence_ids={"E-01"}, as_of=date(2026, 12, 11))
    assert "no-evidence-link" in {f.code for f in result.findings}
    assert result.ready_for_submission  # traceability warning is moderate, not an automatic veto


def test_closed_item_requires_resolution_rationale():
    result = assess_objections([objection(status="Closed", response="Addressed.")],
                               evidence_ids=set(), as_of=date(2026, 12, 11))
    assert "missing-resolution" in {f.code for f in result.findings}
    assert not result.ready_for_submission


def test_duplicate_ids_and_invalid_dates_are_rejected():
    with pytest.raises(ValueError):
        assess_objections([objection(), objection(objection_id="obj-01")])
    with pytest.raises(ValueError):
        assess_objections([objection(due_date="11/12/2026")])


def test_export_contains_findings_and_guardrails():
    items = [objection()]
    result = assess_objections(items, evidence_ids={"E-01"}, as_of=date(2026, 12, 11))
    report = objections_markdown(items, result, as_of=date(2026, 12, 11))
    assert "Committee question" in report
    assert "does not assess clinical validity" in report
    assert "Further action required" in report
