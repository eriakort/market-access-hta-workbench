import pytest

from ma import model
from ma.pages.psa import _fixed_spec, _uncertain_spec


def test_psa_page_converts_horizon_duration_and_event_counts_to_annual_rates():
    spec = _fixed_spec(6500, 3.0, 0.06, 0.15, 9000, 900)
    assert spec["years_on_therapy"]["value"] == pytest.approx(0.3)
    assert spec["events_avoided"]["value"] == pytest.approx(0.015)


def test_psa_page_uses_non_degenerate_distributions_for_uncertain_inputs():
    spec = _uncertain_spec(
        6500, 3.0, 0.06, 0.15, 9000, 900,
        20, 0.75, 0.015, 0.04, 20, 20,
    )
    assert spec["annual_net_price"]["dist"] == "gamma"
    assert spec["years_on_therapy"]["dist"] == "scaled_beta"
    assert spec["utility_gain"]["dist"] == "scaled_beta"
    assert spec["events_avoided"]["dist"] == "scaled_beta"
    assert spec["event_cost"]["dist"] == "gamma"
    assert spec["standard_care_cost"]["dist"] == "gamma"

    strategies, _ = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=1000, seed=2026)
    costs, qalys = result.incremental("Standard care")
    assert costs["Tirzepatide"].std() > 0
    assert qalys["Tirzepatide"].std() > 0
    assert result.cost["Tirzepatide"].shape == (1000,)
