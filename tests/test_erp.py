import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import app  # noqa: E402

FX = dict(app.FX_DEFAULTS)
ENG, FRA, DEU, ITA, ESP = "England (NICE)", "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)", "Spain (CIPM)"


def default_inputs():
    targets = {c: float(p) for c, p in app.BASE_PRICES.items()}
    rules = {c: v["rule"] for c, v in app.ERP_DEFAULTS.items()}
    baskets = {c: list(v["basket"]) for c, v in app.ERP_DEFAULTS.items()}
    return targets, rules, baskets


@pytest.mark.parametrize("rule,prices,expected", [
    ("Lowest", [3, 1, 2], 1),
    ("Average", [1, 2, 3, 6], 3),
    ("Average of lowest 3", [10, 1, 2, 3], 2),
    ("Average of lowest 3", [4, 2], 3),  # fewer than 3 references: average what exists
    ("Median", [5, 1, 3], 3),
    ("None (no ERP)", [1, 2], None),
    ("Average", [], None),
])
def test_apply_erp_rule(rule, prices, expected):
    assert app.apply_erp_rule(rule, prices) == expected


def test_unknown_rule_raises():
    with pytest.raises(ValueError):
        app.apply_erp_rule("Mode", [1, 2])


def test_country_never_references_itself():
    targets, _, _ = default_inputs()
    rows, _ = app.run_erp_cascade([DEU], targets, {DEU: "Lowest"}, {DEU: [DEU]}, FX)
    assert rows[0]["Final price (local)"] == targets[DEU]
    assert rows[0]["Referenced at launch"] == "—"


def test_only_launched_markets_are_referenced():
    targets, rules, baskets = default_inputs()
    # Italy launches first: nothing in its basket has launched yet, so it keeps its target
    rows, _ = app.run_erp_cascade([ITA, ENG], targets, rules, baskets, FX)
    assert rows[0]["Price at launch (local)"] == targets[ITA]


def test_erp_is_a_ceiling_and_converts_currency():
    targets, rules, baskets = default_inputs()
    order = ["US", ENG, DEU, FRA, ITA]
    rows, _ = app.run_erp_cascade(order, targets, rules, baskets, FX)
    by = {r["Country"]: r for r in rows}
    # Italy (EUR) averages ENG (GBP 2500 -> EUR), FRA 2800 and DEU 2800 at launch
    expected = (2500 / FX["GBP"] + 2800 + 2800) / 3
    assert by[ITA]["Price at launch (local)"] == round(expected)
    for r in rows:
        assert r["Final price (local)"] <= r["Target list price (local)"]


def test_revisions_only_push_prices_down():
    targets, rules, baskets = default_inputs()
    order = list(app.COUNTRIES)
    _, history = app.run_erp_cascade(order, targets, rules, baskets, FX, revision_rounds=3)
    for before, after in zip(history, history[1:]):
        for c in order:
            assert after[c] <= before[c] + 1e-9


def test_launch_order_changes_prices():
    """Launching a low-price market early should lower prices that reference it."""
    targets, rules, baskets = default_inputs()
    late = ["US", ENG, DEU, FRA, ITA, ESP]
    early = ["US", ESP, ENG, DEU, FRA, ITA]
    rows_late, _ = app.run_erp_cascade(late, targets, rules, baskets, FX)
    rows_early, _ = app.run_erp_cascade(early, targets, rules, baskets, FX)
    de_late = next(r for r in rows_late if r["Country"] == DEU)["Price at launch (local)"]
    de_early = next(r for r in rows_early if r["Country"] == DEU)["Price at launch (local)"]
    assert de_early < de_late
