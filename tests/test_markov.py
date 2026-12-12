"""Golden-value tests for ma/markov.py.

These pin the cohort maths the Markov page shows learners: the trace, the
half-cycle correction, mid-point discounting, the ICER against a comparator and
the one-way sensitivity driver. A change in any formula must show up here as a
deliberate decision, not a silent drift.
"""
import numpy as np
import pytest

from ma import markov


# ------------------------------------------------------------------ fixtures
def _toy(cycles=10, p=0.1, cost_a=1000.0, util_a=0.8, cost_b=0.0, util_b=0.5,
         half_cycle=True, discount_rate=0.0, cycle_length=1.0):
    """A two-state model: A leaks into absorbing, dead B with probability p."""
    states = (markov.State("A", cost_a, util_a),
              markov.State("B", cost_b, util_b, dead=True))
    return markov.MarkovModel(
        name="toy",
        states=states,
        transition=np.array([[1.0 - p, p], [0.0, 1.0]]),
        start=(1.0, 0.0),
        cycles=cycles,
        cycle_length=cycle_length,
        discount_rate=discount_rate,
        half_cycle=half_cycle,
    )


# ----------------------------------------------------------- validation
def test_transition_rows_must_sum_to_one():
    with pytest.raises(ValueError, match="must sum to 1"):
        markov.validate_transition([[0.5, 0.4], [0.0, 1.0]])


def test_transition_rejects_negative_and_non_square():
    with pytest.raises(ValueError, match="negative"):
        markov.validate_transition([[1.2, -0.2], [0.0, 1.0]])
    with pytest.raises(ValueError, match="square"):
        markov.validate_transition([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])


def test_transition_rejects_non_finite():
    with pytest.raises(ValueError, match="non-finite"):
        markov.validate_transition([[np.nan, 1.0], [0.0, 1.0]])


def test_cohort_start_is_normalised():
    assert markov.validate_cohort([2.0, 2.0], 2) == pytest.approx([0.5, 0.5])


def test_cohort_start_rejects_empty_and_negative():
    with pytest.raises(ValueError, match="at least one patient"):
        markov.validate_cohort([0.0, 0.0], 2)
    with pytest.raises(ValueError, match="negative"):
        markov.validate_cohort([-0.1, 1.1], 2)


def test_model_rejects_impossible_settings():
    states = (markov.State("A"), markov.State("B"))
    m = np.array([[0.9, 0.1], [0.0, 1.0]])
    with pytest.raises(ValueError, match="at least two states"):
        markov.MarkovModel("one", (markov.State("A"),), np.array([[1.0]]), (1.0,))
    with pytest.raises(ValueError, match="cycles"):
        markov.MarkovModel("x", states, m, (1.0, 0.0), cycles=0)
    with pytest.raises(ValueError, match="discount_rate"):
        markov.MarkovModel("x", states, m, (1.0, 0.0), discount_rate=1.5)
    with pytest.raises(ValueError, match="cycle_length"):
        markov.MarkovModel("x", states, m, (1.0, 0.0), cycle_length=0.0)

def test_model_rejects_non_integer_cycles_non_finite_settings_and_duplicate_states():
    states = (markov.State("A"), markov.State("B"))
    matrix = np.array([[0.9, 0.1], [0.0, 1.0]])
    with pytest.raises(ValueError, match="positive integer"):
        markov.MarkovModel("x", states, matrix, (1.0, 0.0), cycles=2.5)
    with pytest.raises(ValueError, match="finite and positive"):
        markov.MarkovModel("x", states, matrix, (1.0, 0.0), cycle_length=float("nan"))
    with pytest.raises(ValueError, match="finite and between"):
        markov.MarkovModel("x", states, matrix, (1.0, 0.0), discount_rate=float("nan"))
    with pytest.raises(ValueError, match="unique"):
        markov.MarkovModel("x", (markov.State("A"), markov.State("A")),
                           matrix, (1.0, 0.0))


def test_state_and_start_distribution_reject_non_finite_values():
    with pytest.raises(ValueError, match="state cost must be finite"):
        markov.State("A", cost=float("inf"))
    with pytest.raises(ValueError, match="utility must be finite"):
        markov.State("A", utility=float("nan"))
    with pytest.raises(ValueError, match="no greater than 1"):
        markov.State("A", utility=1.1)
    with pytest.raises(ValueError, match="non-finite"):
        markov.validate_cohort([float("nan"), 1.0], 2)


def test_comparison_rejects_invalid_willingness_to_pay():
    result = markov.evaluate(markov.example_models()[0])
    control = markov.evaluate(markov.example_models()[1])
    with pytest.raises(ValueError, match="finite and non-negative"):
        markov.Comparison(result, control, threshold=float("nan"))
    with pytest.raises(ValueError, match="finite and non-negative"):
        markov.Comparison(result, control, threshold=-1)


# --------------------------------------------------------------- the trace
def test_trace_shape_and_initial_state():
    trace = markov.cohort_trace(_toy(cycles=7))
    assert trace.shape == (8, 2)
    assert trace[0] == pytest.approx([1.0, 0.0])


def test_trace_rows_always_sum_to_one():
    trace = markov.cohort_trace(markov.example_models()[0])
    assert trace.sum(axis=1) == pytest.approx(np.ones(trace.shape[0]))


def test_absorbing_state_never_leaks():
    trace = markov.cohort_trace(_toy(cycles=20, p=0.2))
    assert np.all(np.diff(trace[:, 1]) >= -1e-12)
    assert trace[-1, 1] == pytest.approx(1.0 - 0.8 ** 20)


def test_dead_state_must_be_absorbing():
    """A state patients can leave is not death, however it is labelled."""
    with pytest.raises(ValueError, match="marked dead but a patient can leave it"):
        markov.MarkovModel(
            "x", (markov.State("A"), markov.State("Dead", dead=True)),
            np.array([[0.9, 0.1], [0.2, 0.8]]), (1.0, 0.0),
        )


def test_absorbing_states_are_reported():
    assert markov.example_models()[0].absorbing_states() == ("Dead",)


def test_index_lookup_and_unknown_state():
    model = markov.example_models()[0]
    assert model.index("Dead") == 2
    with pytest.raises(ValueError, match="no state named"):
        model.index("Cured")


# ------------------------------------------------------- half-cycle exposure
def test_half_cycle_exposure_is_the_average_of_the_cycle_ends():
    model = _toy(cycles=4, p=0.3)
    trace = markov.cohort_trace(model)
    exposure = markov.cycle_exposure(model, trace)
    assert exposure[0] == pytest.approx((trace[0] + trace[1]) / 2)
    assert exposure.shape == (4, 2)


def test_without_half_cycle_exposure_is_the_cycle_start():
    model = _toy(cycles=4, p=0.3, half_cycle=False)
    trace = markov.cohort_trace(model)
    assert markov.cycle_exposure(model, trace)[1] == pytest.approx(trace[1])


def test_no_mortality_no_discount_gives_exact_horizon():
    """Everyone stays in A: QALYs must equal utility x horizon, either way."""
    for half_cycle in (True, False):
        result = markov.evaluate(_toy(cycles=10, p=0.0, util_a=0.8, half_cycle=half_cycle))
        assert result.total_qaly == pytest.approx(8.0)
        assert result.total_cost == pytest.approx(10_000.0)


def test_cycle_length_scales_qalys():
    """20 half-year cycles with nobody dying is 10 years of utility."""
    result = markov.evaluate(_toy(cycles=20, p=0.0, util_a=0.7, cycle_length=0.5))
    assert result.total_qaly == pytest.approx(7.0)
    assert result.life_years == pytest.approx(10.0)


# ------------------------------------------------------------- discounting
def test_discount_factor_is_midpoint_of_the_first_cycle():
    model = _toy(cycles=3, discount_rate=0.035)
    dfs = markov.discount_factors(model)
    assert dfs[0] == pytest.approx(1.0 / 1.035 ** 0.5)
    assert dfs[2] == pytest.approx(1.0 / 1.035 ** 2.5)


def test_without_half_cycle_discounting_starts_at_one():
    dfs = markov.discount_factors(_toy(cycles=3, discount_rate=0.035, half_cycle=False))
    assert dfs[0] == pytest.approx(1.0)
    assert dfs[1] == pytest.approx(1.0 / 1.035)


def test_discounting_reduces_both_sides():
    result = markov.evaluate(_toy(cycles=15, p=0.05, discount_rate=0.035))
    assert result.discounted_cost < result.undiscounted_cost
    assert result.discounted_qaly < result.undiscounted_qaly
    assert result.total_cost == pytest.approx(result.discounted_cost)
    assert result.total_qaly == pytest.approx(result.discounted_qaly)


def test_zero_discount_leaves_totals_undiscounted():
    result = markov.evaluate(_toy(cycles=12, p=0.05, discount_rate=0.0))
    assert result.discounted_cost == pytest.approx(result.undiscounted_cost)
    assert result.discounted_qaly == pytest.approx(result.undiscounted_qaly)


def test_flows_sum_to_the_totals():
    result = markov.evaluate(_toy(cycles=9, p=0.12, discount_rate=0.035))
    assert len(result.flows) == 9
    assert sum(f.discounted_cost for f in result.flows) == pytest.approx(result.discounted_cost)
    assert sum(f.discounted_qaly for f in result.flows) == pytest.approx(result.discounted_qaly)
    assert sum(f.cost for f in result.flows) == pytest.approx(result.undiscounted_cost)


def test_time_in_state_sums_to_cohort_time():
    model = markov.example_models()[0]
    result = markov.evaluate(model)
    years = result.time_in_state()
    assert sum(years.values()) == pytest.approx(result.cohort_time)
    assert years["Dead"] > 0


def test_life_years_excludes_the_dead_state():
    """Every strategy would look identical if time dead counted as survival."""
    result = markov.evaluate(_toy(cycles=20, p=0.2))
    assert result.life_years < result.cohort_time
    assert result.life_years == pytest.approx(result.cohort_time - result.time_in_state()["B"])
    assert markov.evaluate(_toy(cycles=10, p=0.0)).life_years == pytest.approx(10.0)


# ------------------------------------------------------- parameter overrides
def test_with_transition_sets_the_cell_and_keeps_the_row_at_one():
    model = _toy(p=0.1).with_transition("A", "B", 0.4)
    assert model.transition[0, 1] == pytest.approx(0.4)
    assert model.transition[0].sum() == pytest.approx(1.0)
    assert model.transition[1].sum() == pytest.approx(1.0)


def test_with_transition_rejects_an_impossible_value():
    with pytest.raises(ValueError, match="between 0 and 1"):
        _toy().with_transition("A", "B", 1.4)
    # A row whose only exit is the cell being reduced cannot be rebalanced.
    stuck = markov.MarkovModel(
        "x", (markov.State("A"), markov.State("B"), markov.State("C")),
        np.array([[0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]), (1.0, 0.0, 0.0),
    )
    with pytest.raises(ValueError, match="cannot reach 1"):
        stuck.with_transition("A", "B", 0.6)


def test_with_states_sets_cost_and_utility():
    model = markov.example_models()[0].with_states(**{"On treatment__cost": 2000.0,
                                                     "On treatment__utility": 0.9})
    assert model.states[0].cost == pytest.approx(2000.0)
    assert model.states[0].utility == pytest.approx(0.9)
    with pytest.raises(ValueError, match="only cost and utility"):
        model.with_states(**{"On treatment__note": 1.0})
    with pytest.raises(ValueError, match="expected"):
        model.with_states(bad=1.0)


def test_with_settings_replaces_model_settings():
    model = markov.example_models()[0].with_settings(cycles=5, discount_rate=0.0)
    assert model.cycles == 5
    assert isinstance(model.cycles, int)
    assert model.discount_rate == 0.0
    assert model.horizon_years == pytest.approx(5.0)


# ------------------------------------------------------------- comparison
def test_icer_is_incremental_cost_per_incremental_qaly():
    treated, control = markov.example_models()
    comparison = markov.compare(treated, control, 30_000)
    assert comparison.icer == pytest.approx(
        comparison.incremental_cost / comparison.incremental_qaly)


def test_comparison_status_paths():
    treated, control = markov.example_models()
    comparison = markov.compare(treated, control, 30_000)
    assert comparison.status() in {"Dominant", "Cost-effective", "Above threshold"}
    # a threshold above the ICER must flip the verdict
    assert markov.compare(treated, control, comparison.icer * 2).status() == "Cost-effective"
    assert markov.compare(treated, control, comparison.icer / 2).status() == "Above threshold"


def test_dominance_is_judged_before_the_threshold():
    cheap_and_better = markov.Comparison(
        markov.evaluate(_toy(cost_a=0.0, util_a=0.9, cost_b=1000.0, util_b=0.5)),
        markov.evaluate(_toy(cost_a=1000.0, util_a=0.5, cost_b=1000.0, util_b=0.5)),
        threshold=1.0)
    assert cheap_and_better.status() == "Dominant"


def test_no_health_gain_is_infinite_icer():
    same = _toy()
    comparison = markov.compare(same, same, 30_000)
    assert comparison.icer == float("inf")
    assert comparison.status() == "No health gain"


def test_net_monetary_benefit_sign():
    treated, control = markov.example_models()
    comparison = markov.compare(treated, control, 30_000)
    assert comparison.net_monetary_benefit() == pytest.approx(
        comparison.incremental_qaly * 30_000 - comparison.incremental_cost)
    assert comparison.net_monetary_benefit(0.0) == pytest.approx(-comparison.incremental_cost)


def test_example_models_buy_health_for_money():
    treated, control = markov.example_models()
    comparison = markov.compare(treated, control)
    assert comparison.incremental_qaly > 0
    assert comparison.incremental_cost > 0
    assert comparison.treatment.life_years > comparison.control.life_years


# ------------------------------------------------------------ sensitivity
def test_more_discontinuation_raises_the_icer():
    treated, control = markov.example_models()
    low = markov.compare(treated.with_transition("On treatment", "Off treatment", 0.06), control)
    high = markov.compare(treated.with_transition("On treatment", "Off treatment", 0.20), control)
    assert high.incremental_qaly < low.incremental_qaly
    assert high.icer > low.icer


def test_one_way_sensitivity_sorted_and_reproducible():
    treated, control = markov.example_models()
    base, bars = markov.one_way_sensitivity(treated, control, markov.example_levers(treated, control))
    assert base == pytest.approx(markov.compare(treated, control).icer)
    assert len(bars) == 5
    swings = [b.swing for b in bars]
    assert swings == sorted(swings, reverse=True)

    lever = markov.example_levers(treated, control)[0]
    bar = next(b for b in bars if b.label == lever.label)
    expected = markov.compare(lever.apply(treated, lever.low), lever.apply(control, lever.low)).icer
    assert bar.icer_low == pytest.approx(expected)


def test_one_way_sensitivity_skips_an_empty_range():
    treated, control = markov.example_models()
    flat = markov.Lever("flat", 0.1, 0.1, lambda m, v: m)
    _, bars = markov.one_way_sensitivity(treated, control, [flat])
    assert bars == []


def test_sensitivity_bar_swing_is_infinite_when_undefined():
    bar = markov.SensitivityBar("x", 0.0, 1.0, 20_000.0, float("inf"))
    assert bar.swing == float("inf")
