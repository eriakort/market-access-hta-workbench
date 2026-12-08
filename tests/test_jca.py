import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import REPO_ROOT, app  # noqa: E402

# Dates are entered in local time; CI runs in UTC, so allow one day of clock difference.
CLOCK_TOLERANCE = timedelta(days=1)


def requests(rows):
    return pd.DataFrame(rows, columns=["Member state", "Population", "Comparator"])


# ---------- Consolidation ----------
def test_identical_requests_merge_ignoring_case_and_spaces():
    picos = app.consolidate_picos(requests([
        ("MS01", "All patients", "Docetaxel"),
        ("MS02", "all  patients", "docetaxel "),
        ("MS03", "All patients", "Pemetrexed"),
    ]))
    assert len(picos) == 2
    top = picos.iloc[0]
    assert (top["Population"], top["Comparator"]) == ("All patients", "Docetaxel")  # first spelling kept
    assert top["No. of Member States"] == 2
    assert top["Requested by"] == "MS01, MS02"


def test_same_comparator_different_population_stays_separate():
    picos = app.consolidate_picos(requests([
        ("MS01", "Squamous", "Docetaxel"),
        ("MS02", "Non-squamous", "Docetaxel"),
    ]))
    assert len(picos) == 2


def test_blank_rows_are_ignored_and_ids_are_sequential():
    picos = app.consolidate_picos(requests([
        ("MS01", "A", "X"),
        ("MS02", "", "X"),
        ("MS03", "B", None),
        ("MS04", "B", "Y"),
    ]))
    assert list(picos["PICO"]) == ["PICO 1", "PICO 2"]


def test_empty_input_returns_empty_frame_with_columns():
    picos = app.consolidate_picos(requests([]))
    assert picos.empty
    assert "PICO" in picos.columns


def test_same_state_counted_once_per_pico():
    picos = app.consolidate_picos(requests([("MS01", "A", "X"), ("MS01", "a", "x")]))
    assert picos.iloc[0]["No. of Member States"] == 1


# ---------- Evidence classification ----------
@pytest.mark.parametrize("comp,pop,expected", [
    ("Head-to-head RCT", "Full trial population / pre-specified subgroup", "Direct evidence"),
    ("Head-to-head RCT", "Post-hoc subgroup", "Direct, post-hoc subgroup"),
    ("Indirect comparison feasible", "Full trial population / pre-specified subgroup", "Indirect comparison needed"),
    ("Indirect comparison feasible", "Post-hoc subgroup", "Indirect + post-hoc subgroup"),
    ("No comparative evidence", "Full trial population / pre-specified subgroup", "Evidence gap"),
    ("Head-to-head RCT", "Not studied", "Evidence gap"),
])
def test_classify_pico(comp, pop, expected):
    assert app.classify_pico(comp, pop) == expected


def test_unknown_comparator_evidence_raises():
    with pytest.raises(ValueError):
        app.classify_pico("Expert opinion", "Post-hoc subgroup")


def test_evidence_matrix_defaults_unlisted_items_to_gaps():
    picos = app.consolidate_picos(requests([("MS01", "All", "Docetaxel"), ("MS02", "All", "BSC")]))
    m = app.evidence_matrix(picos, {"docetaxel": "Head-to-head RCT"},
                            {"all": "Full trial population / pre-specified subgroup"})
    status = dict(zip(m["Comparator"], m["Status"]))
    assert status == {"Docetaxel": "Direct evidence", "BSC": "Evidence gap"}
    counts = app.status_counts(m)
    assert sum(counts.values()) == len(m)
    assert counts["Evidence gap"] == 1


# ---------- Facts file ----------
def test_jca_facts_are_sourced_and_dated():
    facts = pd.read_csv(REPO_ROOT / "data" / "jca_facts.csv", dtype=str, keep_default_na=False)
    assert set(facts["topic"]) <= {"Scope", "Process", "Timeline", "Experience"}
    for _, r in facts.iterrows():
        assert r["source_url"].startswith("https://"), r["fact"]
        assert date.fromisoformat(r["last_verified"]) <= date.today() + CLOCK_TOLERANCE


# ---------- Module ----------
def test_default_case_in_the_app():
    at = AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=60).run()
    at.sidebar.radio[0].set_value("🇪🇺 EU JCA & PICO Scoping").run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    # 12 requests; "docetaxel" and "Docetaxel" merge -> 8 unique PICOs
    assert metrics["Requests"] == "12"
    assert metrics["Consolidated PICOs"] == "8"
    assert int(metrics["Direct evidence"]) + int(metrics["Need an indirect comparison"]) \
        + int(metrics["Evidence gaps"]) == 8
