"""Tests for the NICE severity modifier and the price-to-threshold solver."""
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import app  # noqa: E402


# ---------- Severity modifier ----------
@pytest.mark.parametrize("absolute,proportional,expected", [
    (0, 0.0, 1.0),
    (11.99, 0.849, 1.0),
    (12, 0.10, 1.2),      # absolute shortfall triggers x1.2
    (5, 0.85, 1.2),       # proportional shortfall triggers x1.2
    (17.99, 0.949, 1.2),
    (18, 0.10, 1.7),      # absolute shortfall triggers x1.7
    (2, 0.95, 1.7),       # proportional shortfall triggers x1.7
    (12, 0.96, 1.7),      # the higher of the two weights applies
])
def test_severity_weight_cutoffs(absolute, proportional, expected):
    assert app.severity_weight(absolute, proportional) == expected


def test_qaly_shortfall():
    a, p = app.qaly_shortfall(12.0, 1.0)
    assert a == pytest.approx(11.0)
    assert p == pytest.approx(11 / 12)


def test_qaly_shortfall_handles_zero_population_qalys():
    assert app.qaly_shortfall(0.0, 0.0) == (0.0, 0.0)


# ---------- Price solver ----------
def test_price_fraction_reproduces_threshold():
    # ICER at the solved price must equal the threshold
    threshold, dq, w, drug, other = 35000, 4.5, 1.2, 300000, 40000
    f = app.max_price_fraction(threshold, dq, w, drug, other)
    assert (drug * f + other) / (dq * w) == pytest.approx(threshold)


def test_mission_7_numbers():
    # Hand-checked: 50.3% discount with x1.2, 60.8% without
    with_mod = app.max_price_fraction(35000, 4.5, 1.2, 300000, 40000)
    without = app.max_price_fraction(35000, 4.5, 1.0, 300000, 40000)
    assert app.describe_required_discount(with_mod) == "50.3%"
    assert app.describe_required_discount(without) == "60.8%"


def test_not_cost_effective_at_any_price():
    f = app.max_price_fraction(35000, 0.8, 1.0, 30000, 200000)
    assert f <= 0
    assert app.describe_required_discount(f) == "Not cost-effective at any price"


def test_no_discount_needed_when_below_threshold():
    f = app.max_price_fraction(35000, 0.8, 1.0, 30000, -2500)
    assert f >= 1
    assert app.describe_required_discount(f) == "None needed"


def test_price_does_not_drive_icer_without_drug_cost():
    assert app.max_price_fraction(35000, 0.8, 1.0, 0, 1000) is None
    assert app.describe_required_discount(None) == "—"


def test_severity_weight_lowers_required_discount():
    base = app.max_price_fraction(30000, 2.0, 1.0, 100000, 0)
    weighted = app.max_price_fraction(30000, 2.0, 1.7, 100000, 0)
    assert weighted > base
