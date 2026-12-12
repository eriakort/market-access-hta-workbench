import numpy as np
import pytest
from ma.competing_risks import fit_competing_risks, bootstrap_cumulative_incidence

def test_probability_conservation_and_monotonicity():
    r = fit_competing_risks([1,2,2,3,4,5], [1,2,0,1,0,2])
    total = r.survival.copy()
    for values in r.cumulative_incidence.values():
        assert np.all(np.diff(values) >= -1e-12)
        total += values
    assert np.allclose(total, 1)
    assert np.all(np.diff(r.survival) <= 1e-12)

def test_competing_event_is_not_treated_as_ordinary_censoring():
    r = fit_competing_risks([1,2,3,4], [1,2,0,0])
    assert r.cumulative_incidence[1][0] == pytest.approx(.25)
    assert r.cumulative_incidence[2][1] == pytest.approx(.25)
    assert r.survival[1] == pytest.approx(.5)
    assert r.cumulative_incidence[1][1] < 1-r.survival[1]

def test_tied_events_share_pre_event_survival():
    r = fit_competing_risks([1,1,2,3], [1,2,0,0])
    assert r.cumulative_incidence[1][0] == pytest.approx(.25)
    assert r.cumulative_incidence[2][0] == pytest.approx(.25)
    assert r.survival[0] == pytest.approx(.5)

def test_step_evaluation():
    r = fit_competing_risks([1,2,3], [1,2,0])
    x = r.at([0,1,1.5,2,4])
    assert x["cumulative_incidence"][1][0] == 0
    assert x["cumulative_incidence"][1][1] == pytest.approx(1/3)
    assert x["cumulative_incidence"][2][3] == pytest.approx(1/3)
    assert x["survival"][-1] == pytest.approx(1/3)

@pytest.mark.parametrize("t,e", [([1],[1]), ([1,np.nan],[1,0]), ([0,1],[1,0]), ([1,2],[-1,0]), ([1,2],[0,0]), ([1,2],[1.5,0])])
def test_invalid_data(t,e):
    with pytest.raises(ValueError):
        fit_competing_risks(t,e)

def test_reproducible_bootstrap():
    t=[1,2,3,4,5,6,7,8,9,10,11,12]
    e=[1,2,1,0,2,1,0,2,1,0,2,1]
    a=bootstrap_cumulative_incidence(t,e,[2,4,8],draws=100,seed=7)
    b=bootstrap_cumulative_incidence(t,e,[2,4,8],draws=100,seed=7)
    assert a.accepted_draws == b.accepted_draws
    for c in a.point_estimates:
        assert np.allclose(a.lower[c],b.lower[c])
        assert np.allclose(a.upper[c],b.upper[c])
        assert np.all(a.lower[c] <= a.upper[c])
        assert np.all((a.point_estimates[c]>=0)&(a.point_estimates[c]<=1))

def test_bootstrap_validates_grid_and_draw_count():
    with pytest.raises(ValueError):
        bootstrap_cumulative_incidence([1,2,3],[1,2,0],[2,1],draws=100)
    with pytest.raises(ValueError):
        bootstrap_cumulative_incidence([1,2,3],[1,2,0],[1,2],draws=10)


from ma.competing_risks import compare_competing_risks, bootstrap_competing_risks_comparison


def test_two_arm_comparison_reports_cif_difference_and_ratio():
    result = compare_competing_risks(
        [1, 2, 3, 4], [1, 1, 0, 0],
        [1, 2, 3, 4], [1, 2, 0, 0],
        [1, 2, 3, 4],
    )
    assert result["risk_difference"][1][1] == pytest.approx(.25)
    assert result["risk_difference"][2][1] == pytest.approx(-.25)
    assert result["risk_ratio"][1][1] == pytest.approx(2.0)
    assert result["risk_ratio"][2][1] == pytest.approx(0.0)


def test_comparison_supports_cause_absent_from_one_arm():
    result = compare_competing_risks(
        [1, 2, 3, 4], [1, 1, 0, 0],
        [1, 2, 3, 4], [2, 2, 0, 0],
        [2],
    )
    assert result["treatment_cif"][2][0] == pytest.approx(0.0)
    assert result["comparator_cif"][1][0] == pytest.approx(0.0)


def test_comparison_rejects_horizon_beyond_shorter_arm_followup():
    with pytest.raises(ValueError):
        compare_competing_risks([1, 2, 3], [1, 2, 0],
                                [1, 2, 4], [1, 2, 0], [3.5])


def test_stratified_comparison_bootstrap_is_reproducible():
    tt, te = [1,2,3,4,5,6,7,8], [1,2,1,0,2,1,0,2]
    ct, ce = [1,2,3,4,5,6,7,8], [2,2,1,0,1,2,0,1]
    a = bootstrap_competing_risks_comparison(tt, te, ct, ce, [2,4,6], draws=100, seed=42)
    b = bootstrap_competing_risks_comparison(tt, te, ct, ce, [2,4,6], draws=100, seed=42)
    assert a.accepted_draws == b.accepted_draws
    for cause in a.difference_lower:
        assert np.allclose(a.difference_lower[cause], b.difference_lower[cause])
        assert np.allclose(a.difference_upper[cause], b.difference_upper[cause])
        assert np.all(a.difference_lower[cause] <= a.difference_upper[cause])
