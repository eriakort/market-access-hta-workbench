"""Tests for the professional competency and evidence framework."""
from datetime import date

from ma.professional_development import (
    FRAMEWORK_DOMAINS, Assessment, assess_all, assessment_state,
    build_evidence_plan, load_framework, policy_data_quality,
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
    assert assessment_state(Assessment(mastery_evidence=evidence, rubric=(4, 4, 4, 4, 4))) == "mastery"
    assert assessment_state(Assessment(demonstration="I independently built and checked the model, documented the assumptions and explained the decision implications to the project team.", mastery_evidence=evidence, rubric=(4, 4, 2, 4, 4))) == "demonstrated"
    assert assessment_state(Assessment(mastery_evidence=evidence, rubric=(4, 4, 4, 4, 4), demonstration="")) == "mastery"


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
