"""Checks on data/hta_markets.csv and data/thresholds.csv.

These run on every push, so a broken edit to the data files fails CI
instead of failing in front of a user.
"""
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import REPO_ROOT, app  # noqa: E402

# Dates are entered in local time; CI runs in UTC, so allow one day of clock difference.
CLOCK_TOLERANCE = timedelta(days=1)

DATA = REPO_ROOT / "data"


@pytest.fixture(scope="module")
def markets():
    return pd.read_csv(DATA / "hta_markets.csv", dtype=str, keep_default_na=False)


@pytest.fixture(scope="module")
def thresholds():
    return pd.read_csv(DATA / "thresholds.csv", dtype=str, keep_default_na=False)


def test_files_load_through_the_app_loader():
    m, t = app.load_policy_data(*app._data_signature())
    assert len(m) == len(app.COUNTRIES) and len(t) == len(app.COUNTRIES)


def test_one_row_per_market(markets, thresholds):
    for df in (markets, thresholds):
        assert sorted(df["market"]) == sorted(app.COUNTRIES)
        assert not df["market"].duplicated().any()


@pytest.mark.parametrize("col", ["status_as_of", "last_verified"])
def test_dates_are_iso_and_not_in_the_future(markets, col):
    for value in markets[col]:
        if value:
            assert date.fromisoformat(value) <= date.today() + CLOCK_TOLERANCE, value


def test_verified_rows_have_a_source_and_date(markets):
    for _, r in markets.iterrows():
        assert r["verified"] in {"yes", "partial", "no"}
        if r["verified"] in {"yes", "partial"}:
            assert r["source_url"].startswith("https://"), r["market"]
            assert r["last_verified"], r["market"]


def test_threshold_ranges_are_consistent(thresholds):
    for _, r in thresholds.iterrows():
        assert r["currency"] in app.CURRENCIES
        assert bool(r["low"]) == bool(r["high"]), r["market"]
        if r["low"]:
            assert int(r["low"]) <= int(r["high"]), r["market"]


def test_threshold_dict_matches_file(thresholds):
    for _, r in thresholds.iterrows():
        t = app.THRESHOLDS[r["market"]]
        assert t["currency"] == r["currency"]
        assert t["low"] == (int(r["low"]) if r["low"] else None)


def test_loader_rejects_unknown_currency(tmp_path):
    shutil.copytree(DATA, tmp_path / "data")
    p = tmp_path / "data" / "thresholds.csv"
    p.write_text(p.read_text(encoding="utf-8").replace(",GBP,", ",GPB,", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown currencies"):
        app.load_policy_data(*app._data_signature(tmp_path / "data"))


def test_loader_rejects_missing_market(tmp_path):
    shutil.copytree(DATA, tmp_path / "data")
    p = tmp_path / "data" / "hta_markets.csv"
    df = pd.read_csv(p, dtype=str, keep_default_na=False)
    df[df["market"] != "US"].to_csv(p, index=False)
    with pytest.raises(ValueError, match="missing"):
        app.load_policy_data(*app._data_signature(tmp_path / "data"))


@pytest.mark.parametrize("verified,last,expected_start", [
    ("yes", "2026-12-01", "✅"),
    ("partial", "2026-12-01", "🟡"),
    ("no", "2026-12-01", "⚠️ Not verified"),
    ("yes", "", "⚠️ Not verified"),
    ("yes", "2025-01-01", "⚠️ Stale"),
])
def test_verification_label(verified, last, expected_start):
    label = app.verification_label(verified, last, today=date(2026, 12, 8))
    assert label.startswith(expected_start)
