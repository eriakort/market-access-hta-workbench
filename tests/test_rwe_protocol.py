"""Tests for the target-trial protocol and estimand builder."""
from dataclasses import replace

from ma.rwe_protocol import (
    ASSIGNMENT_OPTIONS,
    CONTRAST_OPTIONS,
    TIME_ZERO_OPTIONS,
    TrialProtocol,
    assess_protocol,
    protocol_to_dict,
)


def test_default_protocol_has_a_coherent_estimand_and_no_critical_findings():
    protocol = TrialProtocol()
    assessment = assess_protocol(protocol)
    assert assessment.score >= 70
    assert assessment.ready_for_review
    assert "365 days" in assessment.estimand
    assert "treatment-policy" in assessment.estimand
    assert not any(item.severity == "critical" for item in assessment.findings)


def test_misaligned_time_zero_is_a_critical_protocol_issue():
    protocol = replace(TrialProtocol(), time_zero=TIME_ZERO_OPTIONS[1])
    assessment = assess_protocol(protocol)
    assert not assessment.ready_for_review
    assert any(item.domain == "Time zero" and item.severity == "critical"
               for item in assessment.findings)


def test_observational_design_requires_a_confounding_strategy():
    protocol = replace(TrialProtocol(), confounding_strategy="None specified")
    assessment = assess_protocol(protocol)
    assert not assessment.ready_for_review
    assert any(item.domain == "Confounding control" for item in assessment.findings)


def test_per_protocol_contrast_requires_deviation_handling():
    protocol = replace(
        TrialProtocol(),
        causal_contrast=CONTRAST_OPTIONS[1],
        adherence_strategy="Not specified",
    )
    assessment = assess_protocol(protocol)
    assert any(item.domain == "Adherence" and item.severity == "critical"
               for item in assessment.findings)


def test_missing_competing_risk_and_missing_data_plans_are_flagged():
    protocol = replace(
        TrialProtocol(),
        competing_event_strategy="Competing events not yet addressed",
        missing_data_strategy="Complete-case analysis only",
    )
    assessment = assess_protocol(protocol)
    domains = {item.domain for item in assessment.findings}
    assert {"Competing events", "Missing data"} <= domains


def test_invalid_follow_up_and_blank_core_fields_are_critical():
    protocol = replace(TrialProtocol(), follow_up_days=0, outcome=" ")
    assessment = assess_protocol(protocol)
    assert not assessment.ready_for_review
    assert sum(item.severity == "critical" for item in assessment.findings) >= 2


def test_randomised_target_trial_is_explicitly_labelled_as_hypothetical():
    protocol = replace(TrialProtocol(), assignment_mechanism=ASSIGNMENT_OPTIONS[1])
    assessment = assess_protocol(protocol)
    assert any(item.domain == "Assignment" and item.severity == "info"
               for item in assessment.findings)


def test_export_contains_protocol_estimand_assessment_and_limitations():
    exported = protocol_to_dict(TrialProtocol())
    assert set(exported) == {"protocol", "estimand_statement", "assessment", "limitations"}
    assert exported["assessment"]["ready_for_review"]
    assert isinstance(exported["assessment"]["findings"], list)
