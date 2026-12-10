"""Tests for the professional competency and evidence framework."""
from datetime import date

from ma.professional_development import (
    FRAMEWORK_DOMAINS, Assessment, assess_all, assessment_state,
    build_development_roadmap, build_evidence_plan, load_framework, policy_data_quality,
)


def test_framework_covers_all_thirteen_domains():
    rows = load_framework()
    assert {row.domain for row in rows} == set(FRAMEWORK_DOMAINS)
    assert len(rows) >= 39
    assert len({row.id for row in rows}) == len(rows)


def test_framework_has_four_operational_proficiency_levels():
    for row in load_framework():
        assert len(row.levels) == 4
        assert all(row.levels)


def test_module_visit_alone_is_not_evidence():
    assert assessment_state(Assessment()) == "not_started"
    assert assessment_state(Assessment(exposure=True)) == "exposed"


def test_demonstration_requires_substantive_evidence():
    assert assessment_state(Assessment(demonstration="I opened the module.")) == "not_started"
    assert assessment_state(Assessment(demonstration="I designed and reviewed the analysis plan, checked the assumptions, and documented the resulting decisions.")) == "demonstrated"


def test_mastery_requires_evidence_and_all_rubric_dimensions():
    evidence = "I defended the model structure, validated the assumptions, quantified uncertainty and explained why the recommendation remains appropriate under alternative scenarios."
    trace = dict(evidence_type="Report / analysis", evidence_reference="Dossier v2, section 4", evidence_date="2026-12-01")
    assert assessment_state(Assessment(mastery_evidence=evidence, rubric=(4, 4, 4, 4, 4), **trace)) == "mastery"
    assert assessment_state(Assessment(mastery_evidence=evidence, rubric=(4, 4, 4, 4, 4))) == "not_started"
    assert assessment_state(Assessment(demonstration="I independently built and checked the model, documented the assumptions and explained the decision implications to the project team.", mastery_evidence=evidence, rubric=(4, 4, 2, 4, 4), **trace)) == "demonstrated"
    assert assessment_state(Assessment(mastery_evidence=evidence, rubric=(4, 4, 4, 4, 4), demonstration="", **trace)) == "mastery"


def test_progress_is_not_a_credential_score():
    rows = load_framework()
    result = assess_all(rows, {row.id: Assessment(exposure=True) for row in rows})
    assert result["counts"]["exposed"] == len(rows)
    assert result["counts"]["mastery"] == 0
    assert result["progress_score"] < 50


def test_evidence_plan_maps_workstreams_to_real_competencies():
    rows = load_framework()
    plan = build_evidence_plan("Product X", "Indication Y", "HTA decision", "England")
    ids = {row.id for row in rows}
    assert len(plan["workstreams"]) == 6
    assert all(set(workstream["competencies"]) <= ids for workstream in plan["workstreams"])


def test_evidence_plan_requires_context():
    import pytest
    with pytest.raises(ValueError):
        build_evidence_plan("", "Indication", "Decision", "Market")


def test_policy_data_quality_flags_missing_provenance():
    findings = policy_data_quality(as_of=date(2026, 12, 10))
    us = next(row for row in findings if row["market"] == "US")
    assert us["needs_review"]
    assert "missing source URL" in us["issues"]
    assert us["classification"] == "indicative_benchmark"
    smc = next(row for row in findings if row["market"] == "Scotland (SMC)")
    assert smc["classification"] == "indicative_benchmark"
    france = next(row for row in findings if row["market"] == "France (HAS/CEPS)")
    assert france["classification"] == "no_fixed_threshold"
    ireland = next(row for row in findings if row["market"] == "Ireland (NCPE)")
    assert ireland["classification"] == "indicative_benchmark"
    england = next(row for row in findings if row["market"] == "England (NICE)")
    assert england["classification"] == "official_requirement"
    datasets = {row["dataset"] for row in findings}
    assert {"thresholds", "hta_markets", "jca_facts", "policy_quiz"} <= datasets
    jca = next(row for row in findings if row["dataset"] == "jca_facts")
    assert "verification status not recorded" in jca["issues"]



def test_mastery_rejects_future_or_malformed_evidence_dates():
    from ma.professional_development import Assessment, assessment_state
    evidence = "I defended the model structure, validated the assumptions, quantified uncertainty and explained why the recommendation remains appropriate under alternative scenarios."
    common = dict(
        mastery_evidence=evidence, rubric=(4, 4, 4, 4, 4),
        evidence_type="Model / code", evidence_reference="Model v3, validation tab",
    )
    assert assessment_state(Assessment(**common, evidence_date="not-a-date"), as_of=date(2026, 12, 10)) == "not_started"
    assert assessment_state(Assessment(**common, evidence_date="2026-12-11"), as_of=date(2026, 12, 10)) == "not_started"


def test_mastery_rejects_boolean_and_incomplete_rubric_scores():
    from ma.professional_development import Assessment, assessment_state
    evidence = "I defended the model structure, validated the assumptions, quantified uncertainty and explained why the recommendation remains appropriate under alternative scenarios."
    common = dict(
        mastery_evidence=evidence, evidence_type="Report / analysis",
        evidence_reference="Report v1, section 3", evidence_date="2026-12-01",
    )
    assert assessment_state(Assessment(**common, rubric=(4, 4, 4, 4))) == "not_started"
    assert assessment_state(Assessment(**common, rubric=(4, 4, True, 4, 4))) == "not_started"


def test_weighted_progress_respects_competency_importance():
    from dataclasses import replace
    rows = load_framework()
    high = next(row for row in rows if row.weight == 3)
    low = next(row for row in rows if row.weight == 1)
    high_only = assess_all(rows, {high.id: Assessment(exposure=True)})
    low_only = assess_all(rows, {low.id: Assessment(exposure=True)})
    assert high_only["progress_score"] > low_only["progress_score"]
    assert high_only["by_domain"][high.domain]["progress_score"] > 0


def test_assessment_audit_identifies_incomplete_mastery_claims():
    from ma.professional_development import Assessment, audit_assessments
    rows = load_framework()
    item = rows[0]
    findings = audit_assessments(rows, {
        item.id: Assessment(
            mastery_evidence="A" * 90, rubric=(4, 4, 4, 4, 4),
            evidence_type="", evidence_reference="", evidence_date="",
        )
    }, as_of=date(2026, 12, 10))
    assert len(findings) == 1
    assert "select a recognised evidence type" in findings[0]["issues"]
    assert "add a traceable artefact reference (at least 8 characters)" in findings[0]["issues"]



def test_development_roadmap_prioritises_weighted_proficiency_gaps():
    rows = load_framework()
    high = next(row for row in rows if row.weight == 3)
    low = next(row for row in rows if row.weight == 1)
    roadmap = build_development_roadmap(rows, {
        high.id: {"current_level": 1, "target_level": 3},
        low.id: {"current_level": 1, "target_level": 3},
    })
    assert roadmap["summary"]["gaps_identified"] == 2
    assert roadmap["items"][0]["competency_id"] == high.id
    assert roadmap["items"][0]["priority_score"] == 6
    assert roadmap["items"][0]["priority"] == "Critical"
    assert roadmap["items"][0]["learning_steps"] == list(high.levels[1:3])
    assert roadmap["items"][0]["evidence_milestone"] == high.evidence_example


def test_development_roadmap_omits_competencies_at_or_above_target():
    rows = load_framework()
    item = rows[0]
    roadmap = build_development_roadmap(rows, {
        item.id: {"current_level": 3, "target_level": 3}
    })
    assert roadmap["summary"]["gaps_identified"] == 0
    assert roadmap["items"] == []


def test_development_roadmap_rejects_invalid_or_unknown_levels():
    import pytest
    rows = load_framework()
    item = rows[0]
    with pytest.raises(ValueError, match="current level"):
        build_development_roadmap(rows, {item.id: {"current_level": 0, "target_level": 3}})
    with pytest.raises(ValueError, match="target level"):
        build_development_roadmap(rows, {item.id: {"current_level": 1, "target_level": 5}})
    with pytest.raises(ValueError, match="Unknown competency ids"):
        build_development_roadmap(rows, {"UNKNOWN": {"current_level": 1, "target_level": 3}})


def test_development_roadmap_uses_only_framework_mapped_modules():
    rows = load_framework()
    roadmap = build_development_roadmap(rows, {
        item.id: {"current_level": 1, "target_level": 4} for item in rows
    })
    assert len(roadmap["items"]) == len(rows)
    assert all(row["suggested_module"] == next(item.module for item in rows if item.id == row["competency_id"])
               for row in roadmap["items"])
    assert "self-assessed" in roadmap["guardrail"]
