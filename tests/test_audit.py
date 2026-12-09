"""Tests for the model-audit engine.

The engine's promise is that every verdict is computed from the case data, so
these tests check the *derivation* rather than memorised answers: the fairness
invariant (no unlisted defects), the repair, the ICER impact and the marking.
"""
from dataclasses import replace

import numpy as np
import pytest

from ma import audit, markov


# ---------------------------------------------------------------------------
# Case integrity
# ---------------------------------------------------------------------------


def test_two_packs_are_defined():
    assert [c.key for c in audit.CASES] == ["obesity", "oncology"]


def test_every_candidate_names_a_known_domain():
    domains = {name for name, _ in audit.FRAMEWORK}
    for case in audit.CASES:
        for cand in case.candidates:
            assert cand.domain in domains, f"{cand.id} has unknown domain {cand.domain}"


def test_every_candidate_names_a_registered_check():
    registered = {name for name, _ in audit.CHECKS}
    for case in audit.CASES:
        for cand in case.candidates:
            assert cand.check is None or cand.check in registered


def test_no_unlisted_defects():
    """Fairness invariant: a case never contains a defect the learner cannot tick."""
    for case in audit.CASES:
        breached = {name for name, f in audit.diagnose(case).items() if f.breached}
        offered = {c.check for c in case.candidates if c.check}
        assert breached == offered, f"{case.key}: breached={breached} offered={offered}"


def test_distractors_explain_themselves():
    for case in audit.CASES:
        for cand in case.candidates:
            if cand.check is None:
                assert len(cand.note) > 40, f"{cand.id} distractor needs a real explanation"


def test_case_lookup_and_errors():
    assert audit.case_by_key("obesity").product == "Tirzepatide"
    with pytest.raises(ValueError):
        audit.case_by_key("nope")


def test_candidate_lookup_and_errors():
    case = audit.case_by_key("obesity")
    assert audit.candidate(case, "a1").check == "row_sums"
    with pytest.raises(ValueError):
        audit.candidate(case, "zz")


# ---------------------------------------------------------------------------
# Diagnostics: obesity pack
# ---------------------------------------------------------------------------


def test_obesity_flags_structure_half_cycle_and_horizon():
    findings = audit.diagnose(audit.case_by_key("obesity"))
    assert findings["row_sums"].breached
    assert findings["half_cycle"].breached
    assert findings["horizon"].breached
    for clean in ("dead_absorbing", "discount_parity", "cycle_coherence", "arm_cost_symmetry"):
        assert not findings[clean].breached, clean


def test_row_sums_evidence_quotes_the_actual_total_and_mass():
    finding = audit.diagnose(audit.case_by_key("obesity"))["row_sums"]
    assert "1.080" in finding.evidence
    assert "On treatment" in finding.evidence
    assert "renormalise" in finding.fix.lower()


def test_half_cycle_evidence_is_about_the_missing_claim():
    finding = audit.diagnose(audit.case_by_key("obesity"))["half_cycle"]
    assert "cover note" in finding.evidence
    assert finding.severity == "Material"


def test_horizon_survives_row_repair():
    """The horizon defect must not be an artefact of the row-sum defect."""
    case = audit.case_by_key("obesity")
    normalised = tuple(tuple(v / sum(row) for v in row) for row in case.treated)
    repaired = replace(case, treated=normalised)
    assert audit.diagnose(repaired)["horizon"].breached
    assert not audit.diagnose(repaired)["row_sums"].breached


# ---------------------------------------------------------------------------
# Diagnostics: oncology pack
# ---------------------------------------------------------------------------


def test_oncology_flags_structure_data_consistency():
    findings = audit.diagnose(audit.case_by_key("oncology"))
    for name in ("dead_absorbing", "cycle_coherence", "discount_parity", "arm_cost_symmetry"):
        assert findings[name].breached, name
    for clean in ("row_sums", "half_cycle", "horizon"):
        assert not findings[clean].breached, clean


def test_cycle_coherence_quotes_the_conversion():
    finding = audit.diagnose(audit.case_by_key("oncology"))["cycle_coherence"]
    assert "0.76%" in finding.evidence
    assert "0.25-year" in finding.evidence


def test_discount_parity_names_both_rates():
    finding = audit.diagnose(audit.case_by_key("oncology"))["discount_parity"]
    assert "0.0%" in finding.evidence and "3.5%" in finding.evidence


def test_arm_cost_symmetry_names_the_leaked_state():
    finding = audit.diagnose(audit.case_by_key("oncology"))["arm_cost_symmetry"]
    assert "Progressed" in finding.evidence and "Post-infusion" in finding.evidence


def test_dead_absorbing_names_the_state_and_share():
    finding = audit.diagnose(audit.case_by_key("oncology"))["dead_absorbing"]
    assert "Dead" in finding.evidence and "3.0%" in finding.evidence


# ---------------------------------------------------------------------------
# A clean model has no findings
# ---------------------------------------------------------------------------


def _clean_obesity() -> audit.AuditCase:
    case = audit.case_by_key("obesity")
    return replace(
        case,
        treated=((0.800, 0.110, 0.090), (0.020, 0.910, 0.070), (0.000, 0.000, 1.000)),
        control=((0.010, 0.890, 0.100), (0.010, 0.890, 0.100), (0.000, 0.000, 1.000)),
        applies_half_cycle=True,
        cycles=60,
    )


def test_clean_variant_has_no_breached_findings():
    findings = audit.diagnose(_clean_obesity())
    assert [name for name, f in findings.items() if f.breached] == []


def test_clean_variant_scores_zero_with_no_selection():
    result = audit.score(_clean_obesity(), [])
    assert result.defects == 0
    assert result.score == 0.0
    assert result.recall == 1.0


# ---------------------------------------------------------------------------
# Repair
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("key", [c.key for c in audit.CASES])
def test_repair_returns_runnable_models(key):
    treated, control = audit.repair(audit.case_by_key(key))
    assert isinstance(treated, markov.MarkovModel)
    assert np.allclose(treated.transition.sum(axis=1), 1.0)
    assert np.allclose(control.transition.sum(axis=1), 1.0)
    comparison = markov.compare(treated, control)
    assert np.isfinite(comparison.icer)


def test_repair_normalises_the_offending_row():
    treated, _ = audit.repair(audit.case_by_key("obesity"))
    assert np.isclose(treated.transition[0].sum(), 1.0)
    assert np.isclose(treated.transition[0][2], 0.090 / 1.080, atol=1e-9)


def test_repair_makes_dead_absorbing():
    treated, _ = audit.repair(audit.case_by_key("oncology"))
    dead = treated.index("Dead")
    assert np.isclose(treated.transition[dead][dead], 1.0)
    assert np.isclose(treated.transition[dead].sum(), 1.0)


def test_repair_converts_annual_rates_to_quarterly():
    treated, _ = audit.repair(audit.case_by_key("oncology"))
    dead = treated.index("Dead")
    # The converted death probability from "Progressed" is 1-(1-0.03)^0.25 before renormalising.
    converted = 1 - (1 - 0.03) ** 0.25
    converted_self = 1 - (1 - 0.97) ** 0.25
    progressed = treated.index("Progressed")
    assert treated.transition[progressed][dead] == pytest.approx(
        converted / (converted_self + converted), rel=1e-6
    )


def test_repair_aligns_discount_rates():
    treated, control = audit.repair(audit.case_by_key("oncology"))
    assert treated.discount_rate == pytest.approx(control.discount_rate)
    assert treated.discount_rate == pytest.approx(0.035)


def test_repair_extends_a_lifetime_horizon():
    case = audit.case_by_key("obesity")
    treated, _ = audit.repair(case)
    assert treated.cycles > case.cycles
    assert treated.horizon_years >= 40


def test_repair_applies_half_cycle_correction():
    treated, _ = audit.repair(audit.case_by_key("obesity"))
    assert treated.half_cycle is True


def test_repair_leaves_control_start_intact():
    case = audit.case_by_key("oncology")
    _, control = audit.repair(case)
    assert control.start[control.index("Progression-free")] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Impact
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("key", [c.key for c in audit.CASES])
def test_impact_is_finite_and_explained(key):
    impact = audit.impact(audit.case_by_key(key))
    assert np.isfinite(impact.icer_submitted)
    assert np.isfinite(impact.icer_repaired)
    assert impact.note
    assert impact.status_repaired in {
        "Cost-effective", "Above threshold", "Dominant", "Dominated", "No health gain"
    }


def test_impact_note_matches_the_direction_of_the_change():
    impact = audit.impact(audit.case_by_key("obesity"))
    moved = impact.icer_moved
    if moved > 1:
        assert "raises" in impact.note
    elif moved < -1:
        assert "lowers" in impact.note


def test_impact_horizon_reports_the_repaired_horizon():
    impact = audit.impact(audit.case_by_key("obesity"))
    assert impact.horizon_repaired > 20


def test_with_states_changes_the_repaired_icer():
    case = audit.case_by_key("obesity")
    cheaper = audit.with_states(case, **{"On treatment__cost": 1400.0})
    assert cheaper.treated_states[0].cost == pytest.approx(1400.0)
    assert cheaper.control_states[0].cost == pytest.approx(1400.0)
    assert audit.impact(cheaper).icer_repaired != pytest.approx(audit.impact(case).icer_repaired)


def test_with_states_rejects_unknown_fields():
    case = audit.case_by_key("obesity")
    with pytest.raises(ValueError):
        audit.with_states(case, **{"On treatment__mortality": 0.1})
    with pytest.raises(ValueError):
        audit.with_states(case, bad_key=1.0)


# ---------------------------------------------------------------------------
# Marking
# ---------------------------------------------------------------------------


def test_perfect_audit_scores_one_hundred():
    case = audit.case_by_key("obesity")
    result = audit.score(case, list(audit.defect_ids(case)))
    assert result.score == 100.0
    assert result.precision == 1.0 and result.recall == 1.0
    assert result.false_alarms == ()
    assert result.missed == ()
    assert "Reviewer-ready" in result.verdict


def test_empty_audit_scores_zero_and_misses_everything():
    case = audit.case_by_key("oncology")
    result = audit.score(case, [])
    assert result.score == 0.0
    assert result.recall == 0.0
    assert len(result.missed) == result.defects == 4


def test_ticking_everything_finds_all_but_costs_precision():
    case = audit.case_by_key("oncology")
    result = audit.score(case, [c.id for c in case.candidates])
    assert result.recall == 1.0
    assert len(result.false_alarms) == 3
    assert result.precision < 0.6
    assert result.score < 100


def test_false_alarm_only_scores_zero():
    case = audit.case_by_key("obesity")
    distractors = [c.id for c in case.candidates if c.check is None]
    result = audit.score(case, distractors)
    assert result.score == 0.0
    assert result.precision == 0.0
    assert set(result.false_alarms) == set(distractors)


def test_partial_audit_sits_between():
    case = audit.case_by_key("obesity")
    defects = list(audit.defect_ids(case))
    result = audit.score(case, defects[:2])
    assert 0 < result.score < 100
    assert len(result.found) == 2 and len(result.missed) == len(defects) - 2


def test_cleared_tracks_the_unticked_non_defects():
    case = audit.case_by_key("obesity")
    result = audit.score(case, list(audit.defect_ids(case)))
    distractors = {c.id for c in case.candidates if c.check is None}
    assert set(result.cleared) == distractors


def test_score_is_bounded():
    for case in audit.CASES:
        for selection in ([], [c.id for c in case.candidates], list(audit.defect_ids(case))):
            assert 0.0 <= audit.score(case, selection).score <= 100.0


def test_verdict_wording_tracks_the_score():
    case = audit.case_by_key("obesity")
    assert "Not yet" in audit.score(case, []).verdict
    assert "Reviewer-ready" in audit.score(case, list(audit.defect_ids(case))).verdict


def test_framework_is_sourced():
    assert len(audit.FRAMEWORK) == 5
    assert "Philips" in audit.FRAMEWORK_SOURCE
    assert "AdViSHE" in audit.FRAMEWORK_SOURCE
