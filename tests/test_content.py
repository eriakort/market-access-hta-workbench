"""Integrity checks on the practice-content CSVs.

Every row a learner sees must be usable: a parseable number, a real https
source and a checked date. These tests fail CI rather than the user.
"""
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

DATA = Path(__file__).resolve().parents[1] / "data"
CLOCK_TOLERANCE = timedelta(days=1)

SEGMENTS = DATA / "payer_segments.csv"
GTN = DATA / "gtn_levers.csv"
DOSSIER = DATA / "dossier_sections.csv"
NEGOTIATION = DATA / "negotiation_archetypes.csv"
COMPETENCIES = DATA / "competencies.csv"


def _read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


@pytest.mark.parametrize("path", [SEGMENTS, GTN, DOSSIER, NEGOTIATION, COMPETENCIES])
def test_file_exists_and_has_rows(path):
    df = _read(path)
    assert not df.empty
    assert all(c.strip() == c for c in df.columns)


@pytest.mark.parametrize("path", [SEGMENTS, GTN, DOSSIER, NEGOTIATION])
def test_sources_are_https_and_dated(path):
    df = _read(path)
    for _, r in df.iterrows():
        assert r["source_url"].startswith("https://"), r.iloc[0]
        assert date.fromisoformat(r["last_verified"]) <= date.today() + CLOCK_TOLERANCE
        assert r["source_title"].strip()


def test_segment_shares_sum_to_one():
    df = _read(SEGMENTS)
    assert df["share"].astype(float).sum() == pytest.approx(1.0, abs=1e-6)


def test_segment_frictions_are_probabilities():
    df = _read(SEGMENTS)
    for col in ["pa_pass", "step_pass", "reauth_pass", "adherence"]:
        values = df[col].astype(float)
        assert values.between(0, 1).all(), col
    assert df["tier"].astype(int).between(0, 4).all()
    assert set(df["basis"]) <= {"published", "assumption"}


def test_uncovered_segments_have_tier_zero_and_no_friction():
    df = _read(SEGMENTS)
    for _, r in df[df["covered"] == "False"].iterrows():
        assert int(r["tier"]) == 0
        assert float(r["pa_pass"]) == 0


def test_gtn_levers_form_sane_segment_stacks():
    df = _read(GTN)
    assert set(df["kind"]) == {"pct"}
    assert df["default_pct"].astype(float).between(0, 100).all()
    assert set(df["segment"]) <= {"Commercial", "Medicare Part D", "Medicaid & 340B", "All payers"}
    assert set(df["default_on"]) <= {"True", "False"}
    # A segment stack is its own levers plus the ones that apply to every payer.
    # Rebates for different payer types are not additive, so each stack is
    # checked on its own: even with every lever switched on, one segment must
    # not deduct the whole of WAC.
    for segment in ("Commercial", "Medicare Part D", "Medicaid & 340B"):
        stack = df[df["segment"].isin([segment, "All payers"])]
        assert not stack.empty, segment
        assert stack["default_pct"].astype(float).sum() < 100, segment
        defaults = stack[stack["default_on"] == "True"]
        assert defaults["default_pct"].astype(float).sum() < 100, segment
        assert not defaults.empty, f"{segment} opens with nothing switched on"


def test_dossier_sections_have_required_elements():
    df = _read(DOSSIER)
    assert df["section"].is_unique
    for _, r in df.iterrows():
        assert len(r["required_elements"]) > 20, r["section"]
        assert r["reviewer_question"].endswith("?")
    assert any("PIE" in r["domain"] or "Preapproval" in r["section"] for _, r in df.iterrows())


def test_negotiation_archetypes_cover_major_markets():
    df = _read(NEGOTIATION)
    assert df["archetype"].is_unique
    markets = set(df["market"])
    assert {"US", "NHS England", "Germany", "France"} <= markets
    assert (df["opening_move"].str.len() > 15).all()


def test_competencies_point_at_real_modules():
    import app

    df = _read(COMPETENCIES)
    assert df["competency"].is_unique
    assert set(df["module_key"]) <= set(app.MODULES), set(df["module_key"]) - set(app.MODULES)
