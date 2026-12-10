"""Tests for the RWE design & bias engine.

The cohort is seeded, so these assertions are exact rather than statistical:
the point of the module is that a design choice moves the estimate in a
predictable direction, and that is what is checked here.
"""
import pytest

from ma.rwe import (
    ADJUSTERS,
    COMPARATORS,
    INDEX_RULES,
    Analysis,
    ChecklistItem,
    Design,
    analyse,
    checklist,
    evaluate,
    findings,
    make_cohort,
    reference_design,
    score,
)


@pytest.fixture(scope="module")
def cohort():
    return make_cohort()


@pytest.fixture(scope="module")
def ref(cohort):
    return analyse(cohort, reference_design())


# ------------------------------------------------------------------- the cohort


def test_cohort_is_deterministic():
    assert make_cohort() == make_cohort()


def test_cohort_has_the_requested_size():
    assert len(make_cohort(120)) == 120


def test_treated_patients_are_sicker(cohort):
    """Confounding by indication has to exist for the lesson to land."""
    treated = [p.frailty for p in cohort if p.rx_day is not None]
    untreated = [p.frailty for p in cohort if p.rx_day is None]
    assert sum(treated) / len(treated) > sum(untreated) / len(untreated)


def test_some_patients_never_reach_treatment(cohort):
    """Events before the first prescription are what create immortal time."""
    assert any(p.rx_day is None for p in cohort)
    assert any(p.rx_day is not None for p in cohort)


def test_some_patients_have_a_gap(cohort):
    assert any(p.gap is not None for p in cohort)


# --------------------------------------------------------------- the reference


def test_reference_design_shows_the_drug_is_protective(ref):
    assert ref.n_exposed > 100 and ref.n_comparator > 100
    # Competing-event eligibility changes the seeded reference cohort; the
    # expected protective association is now larger but remains deterministic.
    assert -8.0 < ref.rd < -5.0


def test_reference_risks_are_percentages(ref):
    assert 0.0 < ref.risk_exposed < 100.0
    assert 0.0 < ref.risk_comparator < 100.0


def test_reference_design_triggers_no_findings(cohort):
    design = reference_design()
    assert findings(design, analyse(cohort, design)) == []


def test_reference_checklist_is_complete():
    assert score(checklist(reference_design())) == 100


# ------------------------------------------------------------- the four biases


def test_diagnosis_index_creates_immortal_time(cohort):
    design = Design(index_rule="dx")
    a = analyse(cohort, design)
    assert a.immortal_days > 0
    assert [f.code for f in findings(design, a)] == ["IMMORTAL_TIME"]


def test_immortal_time_flatters_the_drug(cohort, ref):
    a = analyse(cohort, Design(index_rule="dx"))
    assert a.rd < ref.rd


def test_random_index_recruits_prevalent_users(cohort):
    design = Design(index_rule="random")
    a = analyse(cohort, design)
    assert a.prevalent > 0
    assert "PREVALENT_USER" in [f.code for f in findings(design, a)]


def test_prevalent_users_erase_the_benefit(cohort, ref):
    a = analyse(cohort, Design(index_rule="random"))
    assert a.rd > ref.rd


def test_nonuser_comparator_arm_is_populated(cohort):
    """Regression: non-users have no prescription, so they still need an index."""
    a = analyse(cohort, Design(comparator="nonuser"))
    assert a.n_comparator > 100
    assert a.rd != 0.0


def test_nonuser_comparator_flags_confounding(cohort):
    design = Design(comparator="nonuser")
    a = analyse(cohort, design)
    assert "CONFOUNDING_INDICATION" in [f.code for f in findings(design, a)]


def test_ignoring_gaps_loses_events(cohort):
    design = Design(censor_gaps=False)
    a = analyse(cohort, design)
    assert a.events_in_gap > 0
    assert "INFORMATIVE_CENSORING" in [f.code for f in findings(design, a)]


def test_censoring_at_gaps_loses_no_events(cohort):
    a = analyse(cohort, Design(censor_gaps=True))
    assert a.events_in_gap == 0


def test_keeping_prior_events_flags_prevalent_outcome(cohort, ref):
    design = Design(exclude_prior_event=False)
    a = analyse(cohort, design)
    assert a.n_exposed > ref.n_exposed
    assert "PREVALENT_EVENT" in [f.code for f in findings(design, a)]


def test_missing_visit_adjustment_flags_residual_confounding(cohort):
    design = Design(adjust=("age", "sex"))
    a = analyse(cohort, design)
    assert "RESIDUAL_CONFOUNDING" in [f.code for f in findings(design, a)]


def test_full_adjustment_removes_the_confounding_finding(cohort):
    design = Design(adjust=tuple(ADJUSTERS))
    assert findings(design, analyse(cohort, design)) == []


def test_adjustment_moves_the_estimate_toward_the_reference(cohort):
    full = evaluate(cohort, Design())
    minimal = evaluate(cohort, Design(adjust=("age",)))
    assert abs(minimal.bias) > abs(full.bias)


# ------------------------------------------------------------------ the report


def test_every_finding_carries_a_fix_and_a_mechanism(cohort):
    design = Design(index_rule="dx", comparator="nonuser", censor_gaps=False,
                    exclude_prior_event=False, adjust=())
    for f in findings(design, analyse(cohort, design)):
        assert f.fix and f.mechanism and f.message
        assert f.severity in {"negative", "caution", "info", "positive", "neutral"}


def test_comparison_direction_is_measured_not_guessed(cohort):
    assert evaluate(cohort, reference_design()).direction == "no material difference"
    assert evaluate(cohort, Design(index_rule="dx")).direction == "flatters the drug"
    assert evaluate(cohort, Design(adjust=("age",))).direction == "penalises the drug"


def test_comparison_exposes_arms_and_checklist(cohort):
    result = evaluate(cohort, Design())
    assert result.analysis.n_exposed > 0
    assert result.reference.n_exposed > 0
    assert len(result.items) == len(checklist(result.design))
    assert 0 <= result.score <= 100


def test_empty_cohort_is_safe():
    a = analyse([], Design())
    assert a == Analysis()
    assert evaluate([], Design()).direction == "no material difference"


def test_labels_cover_every_option():
    for rule in INDEX_RULES:
        assert Design(index_rule=rule).label()
    for comp in COMPARATORS:
        assert Design(comparator=comp).label()


# ------------------------------------------------------------------ checklist


def test_checklist_index_item_flips_with_the_rule():
    status = {r: {i.code: i.status for i in checklist(Design(index_rule=r))}["INDEX"] for r in INDEX_RULES}
    assert status == {"rx": "pass", "dx": "fail", "random": "fail"}


def test_checklist_censoring_item_flips():
    assert {i.code: i.status for i in checklist(Design(censor_gaps=True))}["CENSORING"] == "pass"
    assert {i.code: i.status for i in checklist(Design(censor_gaps=False))}["CENSORING"] == "fail"


def test_checklist_comparator_item_flips():
    assert {i.code: i.status for i in checklist(Design(comparator="active"))}["COMPARATOR"] == "pass"
    assert {i.code: i.status for i in checklist(Design(comparator="nonuser"))}["COMPARATOR"] == "fail"


def test_checklist_surveillance_item_needs_visits():
    assert {i.code: i.status for i in checklist(Design(adjust=("age",)))}["SURVEILLANCE"] == "fail"
    assert {i.code: i.status for i in checklist(Design(adjust=("visits",)))}["SURVEILLANCE"] == "pass"


def test_score_counts_partial_items_as_half():
    items = [ChecklistItem("a", "A", "pass", ""), ChecklistItem("b", "B", "partial", ""),
             ChecklistItem("c", "C", "fail", ""), ChecklistItem("d", "D", "fail", "")]
    assert score(items) == 38
    assert score([]) == 0
