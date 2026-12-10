import pytest

from ma import evidence_synthesis as es


def test_search_strategy_groups_synonyms_and_concepts():
    result = es.build_search_strategy({
        "population": "obesity; overweight",
        "intervention": "tirzepatide",
        "comparator": "usual care",
        "outcomes": "weight loss; cardiovascular outcome",
    }, ["MEDLINE", "Embase"])
    assert result["query"] == '("obesity" OR "overweight") AND ("tirzepatide") AND ("usual care") AND ("weight loss" OR "cardiovascular outcome")'
    assert result["databases"] == ["MEDLINE", "Embase"]
    assert len(result["limitations"]) == 3


def test_search_strategy_rejects_missing_concepts():
    with pytest.raises(ValueError, match="population"):
        es.build_search_strategy({"population": "", "intervention": "x", "comparator": "y", "outcomes": "z"})


def test_prisma_reconciles_all_stages():
    flow = es.reconcile_prisma(es.PrismaCounts(1000, 20, 120, 700, 5, 100))
    assert flow["records_screened"] == 900
    assert flow["reports_sought"] == 200
    assert flow["reports_assessed"] == 195
    assert flow["studies_included"] == 95
    assert flow["reconciled"] is True


@pytest.mark.parametrize("counts", [
    es.PrismaCounts(-1, 0, 0, 0, 0, 0),
    es.PrismaCounts(10, 0, 11, 0, 0, 0),
    es.PrismaCounts(10, 0, 0, 11, 0, 0),
    es.PrismaCounts(10, 0, 0, 0, 11, 0),
    es.PrismaCounts(10, 0, 0, 0, 0, 11),
])
def test_prisma_rejects_impossible_counts(counts):
    with pytest.raises(ValueError):
        es.reconcile_prisma(counts)


def _trial(**overrides):
    base = {"comparator": "usual care", "population": "adults with obesity",
            "outcome": "weight change", "effect_measure": "mean difference",
            "follow_up": "72 weeks", "effect_modifiers": ["age", "baseline BMI"]}
    return {**base, **overrides}


def test_itc_triage_clear_structural_match_still_needs_expert_review():
    result = es.triage_anchored_itc(_trial(), _trial())
    assert result["status"] == "No structural mismatch detected"
    assert "not proof of transitivity" in result["guardrail"]


def test_itc_triage_flags_missing_common_comparator_as_critical():
    result = es.triage_anchored_itc(_trial(comparator=""), _trial())
    assert result["status"] == "Not currently anchored"
    assert result["findings"][0]["severity"] == "critical"


def test_itc_triage_flags_population_outcome_and_modifier_mismatch():
    result = es.triage_anchored_itc(
        _trial(population="patients with diabetes", outcome="HbA1c"),
        _trial(effect_modifiers=["age", "renal function"]))
    assert result["status"] == "Requires substantive justification"
    assert {f["title"] for f in result["findings"]} >= {
        "Population definition differs", "Outcome definition differs", "Effect-modifier coverage differs"}
