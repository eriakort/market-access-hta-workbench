import pandas as pd
import pytest

from ma.jca_planning import REQUIRED_COLUMNS, export_plan_markdown, plan_evidence


def sample(**overrides):
    row = {
        "PICO ID": "PICO-01", "Member States": "MS01",
        "Population": "All patients", "Comparator": "Standard care",
        "Outcome": "Overall survival", "Evidence type": "Direct comparative",
        "Population fit": "Full / prespecified subgroup", "Outcome maturity": "Mature",
        "Certainty": "Moderate", "Key study / source": "TRIAL-001",
        "Evidence owner": "Clinical", "Next action": "Review final report",
    }
    row.update(overrides)
    return row


def test_direct_mature_prespecified_evidence_is_review_not_auto_approved():
    result = plan_evidence(pd.DataFrame([sample()]))
    row = result.rows.iloc[0]
    assert row["Priority"] == "Review"
    assert "expert appraisal" in row["Assessment"]
    assert result.summary["Distinct PICOs"] == 1


@pytest.mark.parametrize(
    "overrides,priority,assessment",
    [
        ({"Evidence type": "No comparative evidence"}, "Critical", "Evidence gap"),
        ({"Population fit": "Not studied"}, "Critical", "Evidence gap"),
        ({"Evidence type": "Indirect comparison feasible"}, "High", "Indirect comparison required"),
        ({"Population fit": "Post-hoc subgroup"}, "High", "material limitations"),
        ({"Outcome maturity": "Immature"}, "High", "material limitations"),
        ({"Certainty": "Very low"}, "High", "material limitations"),
        ({"Certainty": "Not assessed"}, "Medium", "unassessed"),
    ],
)
def test_priority_rules_expose_key_evidence_limitations(overrides, priority, assessment):
    result = plan_evidence(pd.DataFrame([sample(**overrides)]))
    assert result.rows.iloc[0]["Priority"] == priority
    assert assessment in result.rows.iloc[0]["Assessment"]


def test_one_pico_can_have_distinct_outcome_maturity():
    frame = pd.DataFrame([
        sample(**{"Outcome": "PFS", "Outcome maturity": "Mature"}),
        sample(**{"Outcome": "OS", "Outcome maturity": "Immature"}),
    ])
    result = plan_evidence(frame)
    assert result.summary["Distinct PICOs"] == 1
    assert result.summary["PICO-outcome records"] == 2
    assert set(result.rows["Priority"]) == {"Review", "High"}


def test_duplicate_pico_outcome_is_flagged():
    frame = pd.DataFrame([sample(), sample()])
    result = plan_evidence(frame)
    assert any("duplicate PICO ID + outcome" in item for item in result.findings)


def test_missing_fields_and_unknown_categories_are_flagged():
    row = sample(**{"Comparator": "", "Certainty": "Certain"})
    result = plan_evidence(pd.DataFrame([row]))
    assert any("missing Comparator" in item for item in result.findings)
    assert any("unknown certainty category" in item for item in result.findings)


def test_required_columns_are_enforced():
    with pytest.raises(ValueError, match="Missing required columns"):
        plan_evidence(pd.DataFrame(columns=["PICO ID"]))


def test_markdown_export_contains_priority_actions_and_guardrails():
    frame = pd.DataFrame([sample(), sample(**{
        "PICO ID": "PICO-02", "Evidence type": "Indirect comparison feasible",
        "Population fit": "Post-hoc subgroup", "Outcome maturity": "Immature",
        "Certainty": "Very low", "Next action": "Assess network feasibility",
    })])
    output = export_plan_markdown(product="Drug X", indication="Cancer", frame=frame)
    assert "# PICO evidence plan — Drug X" in output
    assert "PICO-02" in output
    assert "Assess network feasibility" in output
    assert "transitivity" in output
    assert "not a GRADE assessment" in output
