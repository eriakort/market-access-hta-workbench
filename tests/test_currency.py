import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import app  # noqa: E402


def test_every_market_has_a_known_currency():
    assert set(app.CURRENCY) == set(app.COUNTRIES)
    assert set(app.CURRENCY.values()) <= set(app.CURRENCIES)


def test_same_currency_is_identity():
    for cur in app.CURRENCIES:
        assert app.convert(1234.5, cur, cur) == pytest.approx(1234.5)


def test_conversion_uses_default_rates_per_eur():
    # Defaults are units per 1 EUR: GBP 0.8341, USD 1.0801
    assert app.convert(100, "GBP", "EUR") == pytest.approx(100 / 0.8341)
    assert app.convert(25000, "GBP", "USD") == pytest.approx(25000 / 0.8341 * 1.0801)


def test_round_trip_is_lossless():
    for a in app.CURRENCIES:
        for b in app.CURRENCIES:
            assert app.convert(app.convert(500.0, a, b), b, a) == pytest.approx(500.0)


def test_convert_and_format_handle_missing_values():
    assert app.convert(None, "GBP", "EUR") is None
    assert app.fmt_money(None, "EUR") == "—"
    assert app.fmt_money(1234.4, "GBP") == "1,234 GBP"
