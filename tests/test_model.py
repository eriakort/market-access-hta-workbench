"""Golden-value tests for ma/model.py.

These pin the maths the practice modules show users. A change in any formula
must show up here as a deliberate decision, not a silent drift.
"""
import numpy as np
import pytest

from ma import model


# ---------------------------------------------------------------- primitives
def test_icer_is_cost_per_qaly():
    assert model.icer(30000, 1.0) == pytest.approx(30000)


def test_icer_without_health_gain_is_infinite():
    assert model.icer(1000, 0) == float("inf")
    assert model.icer(-5000, 0) == float("inf")


def test_net_monetary_benefit_sign():
    # 0.5 QALY at 30,000 is worth 15,000; paying 10,000 leaves 5,000 of value.
    assert model.net_monetary_benefit(10000, 0.5, 30000) == pytest.approx(5000)
    assert model.net_monetary_benefit(20000, 0.5, 30000) == pytest.approx(-5000)


def test_threshold_price_is_where_nmb_is_zero():
    price = model.threshold_price(other_costs=2000, qaly_gain=0.8, wtp=30000)
    assert price == pytest.approx(22000)
    assert model.net_monetary_benefit(2000 + price, 0.8, 30000) == pytest.approx(0)


def test_threshold_price_without_gain_is_zero():
    assert model.threshold_price(1000, 0, 30000) == 0


# -------------------------------------------------------------- distributions
@pytest.mark.parametrize("spec,target", [
    ({"dist": "normal", "mean": 100, "sd": 10}, 100),
    ({"dist": "gamma", "mean": 60, "sd": 20}, 60),
    ({"dist": "lognormal", "mean": 4200, "sd": 900}, 4200),
    ({"dist": "beta", "mean": 0.62, "sd": 0.09}, 0.62),
    ({"dist": "uniform", "low": 2, "high": 4}, 3),
    ({"dist": "fixed", "value": 7}, 7),
])
def test_sampling_reproduces_the_requested_mean(spec, target):
    draws = model.sample_parameters({"p": spec}, n=100_000, seed=3)["p"]
    assert draws.mean() == pytest.approx(target, rel=0.02)


def test_sampling_is_reproducible_and_seed_dependent():
    spec = {"p": {"dist": "normal", "mean": 0, "sd": 1}}
    a = model.sample_parameters(spec, n=50, seed=99)["p"]
    b = model.sample_parameters(spec, n=50, seed=99)["p"]
    c = model.sample_parameters(spec, n=50, seed=100)["p"]
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)


def test_clamps_are_applied():
    draws = model.sample_parameters({"p": {"dist": "normal", "mean": 0, "sd": 10, "min": 0}}, n=2000, seed=5)["p"]
    assert draws.min() >= 0


@pytest.mark.parametrize("spec,match", [
    ({"dist": "beta", "mean": 1.4, "sd": 0.1}, "between 0 and 1"),
    ({"dist": "beta", "mean": 0.5, "sd": 0.9}, "impossible"),
    ({"dist": "gamma", "mean": 0, "sd": 1}, "positive"),
    ({"dist": "weibull", "mean": 1, "sd": 1}, "unknown distribution"),
])
def test_impossible_distributions_are_rejected(spec, match):
    with pytest.raises(ValueError, match=match):
        model.sample_parameters({"p": spec}, n=10, seed=1)


# ------------------------------------------------------------------------ PSA
def test_obesity_model_base_case_is_near_the_nice_threshold():
    strategies, spec = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=4000, seed=42)
    dcost, dqaly = result.incremental("Standard care")
    icer = dcost["Tirzepatide"].mean() / dqaly["Tirzepatide"].mean()
    # A deliberate teaching case: uncertainty straddles £25-35k per QALY.
    assert 8_000 < icer < 40_000
    assert dqaly["Tirzepatide"].mean() == pytest.approx(0.39, abs=0.06)


def test_psa_is_reproducible():
    strategies, spec = model.build_obesity_model()
    a = model.run_psa(strategies, spec, n=300, seed=11)
    b = model.run_psa(strategies, spec, n=300, seed=11)
    assert np.array_equal(a.cost["Tirzepatide"], b.cost["Tirzepatide"])


def test_ce_probabilities_sum_to_one():
    strategies, spec = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=500, seed=8)
    for wtp in (0, 20000, 50000, 200000):
        assert sum(result.ce_probability(wtp).values()) == pytest.approx(1.0)


def test_high_wtp_favours_the_effective_strategy():
    strategies, spec = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=1000, seed=8)
    assert result.ce_probability(500_000)["Tirzepatide"] > 0.95
    # At zero willingness to pay the cheapest strategy wins.
    assert result.ce_probability(0)["Standard care"] > 0.5


def test_ceac_covers_every_threshold():
    strategies, spec = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=200, seed=2)
    grid = [0, 25000, 35000]
    ceac = result.ceac(grid)
    assert set(ceac) == {"Standard care", "Tirzepatide"}
    assert all(len(v) == len(grid) for v in ceac.values())


def test_evpi_is_positive():
    strategies, spec = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=400, seed=4)
    assert result.evpi(30000) > 0

def test_scaled_beta_samples_are_bounded_and_reproducible():
    spec = {"persistence": {"dist": "scaled_beta", "low": 0.0, "high": 10.0,
                           "mean": 3.0, "sd": 0.8}}
    a = model.sample_parameters(spec, n=2000, seed=91)["persistence"]
    b = model.sample_parameters(spec, n=2000, seed=91)["persistence"]
    assert np.array_equal(a, b)
    assert np.all((a >= 0.0) & (a <= 10.0))
    assert np.mean(a) == pytest.approx(3.0, abs=0.12)


@pytest.mark.parametrize("spec", [
    {"p": {"dist": "scaled_beta", "low": 0, "high": 1, "mean": 0.5, "sd": 0.6}},
    {"p": {"dist": "scaled_beta", "low": 2, "high": 1, "mean": 1.5, "sd": 0.1}},
    {"p": {"dist": "gamma", "mean": 10, "sd": -1}},
    {"p": {"dist": "uniform", "low": 2, "high": 1}},
    {"p": {"dist": "fixed", "value": float("nan")}},
])
def test_distribution_spec_validation_rejects_impossible_values(spec):
    with pytest.raises(ValueError):
        model.validate_distribution_spec(spec)


def test_psa_rejects_strategy_outputs_with_wrong_shape_or_non_finite_values():
    bad_shape = model.Strategy("bad shape", lambda p: np.array([1.0]), lambda p: np.zeros(2))
    with pytest.raises(ValueError, match="exactly 2 draws"):
        model.run_psa([bad_shape, model.Strategy("other", lambda p: np.zeros(2),
                                                lambda p: np.zeros(2))],
                      {"x": {"dist": "fixed", "value": 1}}, n=2)
    bad_values = model.Strategy("bad values", lambda p: np.full(2, np.nan),
                                lambda p: np.zeros(2))
    with pytest.raises(ValueError, match="non-finite"):
        model.run_psa([bad_values, model.Strategy("other", lambda p: np.zeros(2),
                                                  lambda p: np.zeros(2))],
                      {"x": {"dist": "fixed", "value": 1}}, n=2)


def test_psa_reports_monte_carlo_error_separately_from_parameter_uncertainty():
    strategies, spec = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=1000, seed=8)
    probs = result.ce_probability(30000)
    errors = result.probability_mcse(30000)
    intervals = result.probability_interval(30000)
    for name, probability in probs.items():
        assert errors[name] == pytest.approx(np.sqrt(probability * (1 - probability) / 1000))
        assert intervals[name][0] <= probability <= intervals[name][1]
        assert 0 <= intervals[name][0] <= intervals[name][1] <= 1


def test_psa_needs_two_strategies():
    strategies, spec = model.build_obesity_model()
    with pytest.raises(ValueError, match="at least two"):
        model.run_psa(strategies[:1], spec)


def test_golden_fixed_parameter_case():
    """All parameters fixed, so the arithmetic is checkable by hand."""
    spec = {
        "annual_net_price": {"dist": "fixed", "value": 2000},
        "years_on_therapy": {"dist": "fixed", "value": 0.5},
        "utility_gain": {"dist": "fixed", "value": 0.1},
        "events_avoided": {"dist": "fixed", "value": 0.05},
        "event_cost": {"dist": "fixed", "value": 4000},
        "horizon_years": {"dist": "fixed", "value": 10},
        "discount_rate": {"dist": "fixed", "value": 0},
        "standard_care_cost": {"dist": "fixed", "value": 1000},
    }
    # annuity = 10 (no discounting), treated years = 0.5 x 10 = 5
    # drug = 2000 x 5 = 10,000; offset = 0.05 x 4000 x 10 = 2,000
    # incremental cost = 10,000 - 2,000 = 8,000; QALYs = 0.1 x 5 = 0.5
    strategies, _ = model.build_obesity_model()
    result = model.run_psa(strategies, spec, n=5, seed=1)
    dcost, dqaly = result.incremental("Standard care")
    assert dcost["Tirzepatide"] == pytest.approx([8000] * 5)
    assert dqaly["Tirzepatide"] == pytest.approx([0.5] * 5)
    assert model.icer(dcost["Tirzepatide"][0], dqaly["Tirzepatide"][0]) == pytest.approx(16000)


def test_tornado_is_sorted_and_covers_every_uncertain_parameter():
    strategies, spec = model.build_obesity_model()
    base, bars = model.tornado(strategies, spec, ref="Standard care", focus="Tirzepatide", wtp=30000)
    assert np.isfinite(base)
    # Fixed parameters cannot move the result, so they are dropped.
    assert {b.parameter for b in bars} == {
        "annual_net_price", "years_on_therapy", "utility_gain",
        "events_avoided", "event_cost", "standard_care_cost",
    }
    swings = [b.swing for b in bars]
    assert swings == sorted(swings, reverse=True)
    assert all(b.low_value <= b.high_value for b in bars)


# ------------------------------------------------------------------------ GTN
def test_waterfall_arithmetic():
    result = model.gtn_waterfall(12000, [
        {"label": "Rebate", "kind": "pct", "value": 22},
        {"label": "Distribution", "kind": "amount", "value": 500},
    ])
    assert [s.running for s in result.steps] == pytest.approx([9360, 8860])
    assert result.net == pytest.approx(8860)
    assert result.gtn_pct == pytest.approx((12000 - 8860) / 12000 * 100)
    assert result.net_pct == pytest.approx(8860 / 12000 * 100)


def test_net_price_cannot_go_below_zero():
    result = model.gtn_waterfall(100, [{"label": "Everything", "kind": "pct", "value": 150}])
    assert result.net == 0
    assert result.gtn_pct == pytest.approx(100)


def test_no_levers_means_net_equals_wac():
    result = model.gtn_waterfall(5000, [])
    assert result.net == 5000
    assert result.gtn_pct == 0


def test_negative_wac_is_rejected():
    with pytest.raises(ValueError, match="negative"):
        model.gtn_waterfall(-1, [])


# ------------------------------------------------------------------- coverage
def test_segment_access_is_the_product_of_frictions():
    s = model.Segment("Commercial", 1.0, True, 3, pa_pass=0.8, step_pass=0.5,
                      reauth_pass=1.0, adherence=0.5)
    assert s.access == pytest.approx(0.2)


def test_uncovered_segment_has_no_access():
    assert model.Segment("Medicaid", 1.0, False, 0).access == 0
    assert model.Segment("Tier 0", 1.0, True, 0).access == 0


def test_weighted_access_uses_shares():
    segments = [
        model.Segment("A", 0.75, True, 2, adherence=1.0),
        model.Segment("B", 0.25, False, 0),
    ]
    assert model.weighted_access(segments) == pytest.approx(0.75)


def test_weighted_access_of_nothing_is_zero():
    assert model.weighted_access([]) == 0


def test_patient_flow_only_decreases():
    s = model.Segment("Commercial", 1.0, True, 3, pa_pass=0.8, step_pass=0.9,
                      reauth_pass=0.9, adherence=0.6)
    flow = model.patient_flow(1000, s)
    counts = [c for _, c in flow]
    assert counts[0] == 1000
    assert all(a >= b for a, b in zip(counts, counts[1:]))
    assert counts[-1] == pytest.approx(1000 * 0.8 * 0.9 * 0.9 * 0.6)


def test_patient_flow_stops_when_not_covered():
    flow = model.patient_flow(500, model.Segment("Medicaid", 1.0, False, 0))
    assert flow[1][1] == 0
    assert flow[-1][1] == 0


def test_tier_mix_sums_to_one():
    segments = [
        model.Segment("A", 0.5, True, 3),
        model.Segment("B", 0.3, True, 2),
        model.Segment("C", 0.2, False, 0),
    ]
    mix = model.tier_mix(segments)
    assert sum(mix.values()) == pytest.approx(1.0)
    assert mix[0] == pytest.approx(0.2)


# ---------------------------------------------------------------- negotiation
def test_zopa_exists_when_floor_is_below_reservation():
    n = model.Negotiation(list_price=12000, company_floor=6000, payer_reservation=8000)
    assert n.zopa == (6000, 8000)


def test_no_zopa_when_floor_exceeds_reservation():
    n = model.Negotiation(list_price=12000, company_floor=9000, payer_reservation=8000)
    assert n.zopa is None


def test_payer_concedes_toward_the_company_floor():
    n = model.Negotiation(list_price=12000, company_floor=6000, payer_reservation=8000)
    first = n.payer_counter(concession=0.4)
    assert first == pytest.approx(7200)
    # The counter is derived from the transcript, not from hidden state, so the
    # payer's own move has to be recorded before the next round concedes further.
    n.add("company", 7800)
    n.add("payer", first)
    second = n.payer_counter(concession=0.4)
    assert second == pytest.approx(6720)
    assert 6000 <= second < first <= 8000


def test_payer_counter_is_idempotent_for_an_unchanged_transcript():
    n = model.Negotiation(list_price=12000, company_floor=6000, payer_reservation=8000)
    assert n.payer_counter(concession=0.4) == n.payer_counter(concession=0.4)


def test_agreement_is_detected_and_scored():
    n = model.Negotiation(list_price=12000, company_floor=6000, payer_reservation=8000)
    n.add("company", 7500)
    assert n.status() == "Agreement reached"
    score = n.score()
    assert score["value_captured"] == pytest.approx(75.0)
    assert score["speed"] == pytest.approx(80.0)
    assert score["total"] == pytest.approx(80.0)
    assert 0 <= score["total"] <= 100


def test_offer_above_payer_ceiling_is_not_an_agreement():
    n = model.Negotiation(list_price=12000, company_floor=6000, payer_reservation=8000)
    n.add("company", 8500)
    assert n.agreed_price is None
    assert n.status() == "Company offer above payer ceiling"


def test_payer_offer_below_floor_is_flagged():
    n = model.Negotiation(list_price=12000, company_floor=6000, payer_reservation=8000)
    n.add("payer", 5000)
    assert n.status() == "Payer offer below company floor"
    assert n.score()["total"] < 15


def test_discount_percentage():
    n = model.Negotiation(list_price=10000, company_floor=5000, payer_reservation=8000)
    assert n.discount_pct(7500) == pytest.approx(25.0)


def test_invalid_party_is_rejected():
    n = model.Negotiation(list_price=100, company_floor=50, payer_reservation=80)
    with pytest.raises(ValueError, match="party"):
        n.add("regulator", 60)
