import numpy as np
import pytest
from ma.academy_models import (ModelInputError, compare_diagnostic_strategies,
    compare_markov_strategies, diagnostic_strategy, markov_psa, run_cohort_markov,
    validate_transition_matrix)
from ma.academy_curriculum import TRACKS, stage_key, stages_for_category


def test_diagnostic_branches_sum_to_one_and_are_conditionally_correct():
    r = diagnostic_strategy(.2, .9, .8, 50, 1000, .2, .01)
    assert sum(r["branches"].values()) == pytest.approx(1)
    assert [r["branches"][k] for k in ("true_positive", "false_negative", "false_positive", "true_negative")] == pytest.approx([.18, .02, .16, .64])


@pytest.mark.parametrize("kwargs", [{"prevalence": -.1}, {"sensitivity": 1.1}, {"specificity": float("nan")}])
def test_diagnostic_rejects_invalid_probabilities(kwargs):
    p = dict(prevalence=.2, sensitivity=.9, specificity=.9, test_cost=50, treatment_cost=1000, treatment_qaly_gain=.2)
    p.update(kwargs)
    with pytest.raises(ModelInputError):
        diagnostic_strategy(**p)


def test_diagnostic_rejects_non_finite_cost_and_qaly_inputs():
    with pytest.raises(ModelInputError, match="finite and non-negative"):
        diagnostic_strategy(.2, .9, .9, float("nan"), 1000, .2)
    with pytest.raises(ModelInputError, match="finite and non-negative"):
        diagnostic_strategy(.2, .9, .9, 50, 1000, float("inf"))


def test_diagnostic_comparison_uses_incremental_outcomes():
    a = diagnostic_strategy(.2, .9, .9, 50, 1000, .2)
    b = diagnostic_strategy(.2, .6, .7, 0, 1000, .2)
    r = compare_diagnostic_strategies(a, b)
    assert r["incremental_cost"] == pytest.approx(a["expected_cost"] - b["expected_cost"])
    assert r["incremental_qaly"] == pytest.approx(a["expected_qaly_gain"] - b["expected_qaly_gain"])


def test_transition_matrix_rejects_unbalanced_rows_not_renormalise():
    with pytest.raises(ModelInputError, match="sum to 1"):
        validate_transition_matrix([[.8, .3], [0, 1]], absorbing_states=[1])


def test_transition_matrix_checks_absorbing_state():
    with pytest.raises(ModelInputError, match="absorbing"):
        validate_transition_matrix([[.8, .2], [.1, .9]], absorbing_states=[1])


def test_markov_cohort_conserves_population_and_death_is_absorbing():
    m = [[.8, .15, .05], [.1, .7, .2], [0, 0, 1]]
    r = run_cohort_markov(m, [.9, .6, 0], [200, 1500, 0], 10, absorbing_states=[2])
    assert r.trace.shape == (11, 3)
    assert np.all(r.trace >= 0)
    assert np.allclose(r.trace.sum(axis=1), 1)
    assert r.trace[-1, 2] >= r.trace[0, 2]
    assert r.total_qalys > 0


def test_markov_rejects_bad_cohort_and_reward_vector():
    m = [[.8, .15, .05], [.1, .7, .2], [0, 0, 1]]
    with pytest.raises(ModelInputError, match="sum to 1"):
        run_cohort_markov(m, [.9, .6, 0], [200, 1500, 0], 4, initial_state=[.8, .3, 0], absorbing_states=[2])
    with pytest.raises(ModelInputError, match="one value"):
        run_cohort_markov(m, [.9, .6], [200, 1500, 0], 4, absorbing_states=[2])


def test_half_cycle_correction_uses_midpoint_occupancy():
    m = [[.5, .5], [0, 1]]
    hcc = run_cohort_markov(m, [1, 0], [0, 0], 1, discount_qaly=0)
    no_hcc = run_cohort_markov(m, [1, 0], [0, 0], 1, discount_qaly=0, half_cycle_correction=False)
    assert hcc.total_qalys == pytest.approx(.75)
    assert no_hcc.total_qalys == pytest.approx(1)


def test_markov_incremental_nmb_formula():
    m = [[.8, .15, .05], [.1, .7, .2], [0, 0, 1]]
    b = run_cohort_markov(m, [.9, .6, 0], [200, 1500, 0], 5, absorbing_states=[2])
    a = run_cohort_markov([[.83, .12, .05], [.12, .7, .18], [0, 0, 1]], [.9, .6, 0], [300, 1500, 0], 5, absorbing_states=[2])
    r = compare_markov_strategies(a, b, 30000)
    assert r["incremental_nmb"] == pytest.approx(30000 * r["incremental_qaly"] - r["incremental_cost"])


def test_markov_psa_reproducible_and_ceac_bounded():
    a = [[.85, .10, .05], [.08, .72, .20], [0, 0, 1]]
    b = [[.80, .15, .05], [.05, .70, .25], [0, 0, 1]]
    args = (a, b, [.9, .6, 0], [.9, .6, 0], [300, 1500, 0], [200, 1600, 0], 5, [0, 20000, 50000])
    x, y = markov_psa(*args, iterations=80, seed=7), markov_psa(*args, iterations=80, seed=7)
    assert np.allclose(x["incremental_cost"], y["incremental_cost"])
    assert np.allclose(x["ceac"], y["ceac"])
    assert np.all((x["ceac"] >= 0) & (x["ceac"] <= 1))


def test_curriculum_has_ten_unique_stages_and_primary_domain_tags():
    for key, track in TRACKS.items():
        ids = [s["id"] for s in track["stages"]]
        assert len(ids) == 10 and len(set(ids)) == 10
        assert all(s["primary"] in {"HEOR", "Market Access"} for s in track["stages"])
        assert stage_key(key, ids[0]) == f"{key}:{ids[0]}"
    assert len(stages_for_category("professional", "Market Access")) == 1
