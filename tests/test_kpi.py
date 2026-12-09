"""Checks on the access KPI dashboard: the case file, the series, the diagnosis and the scoring.

The interesting property is that the exercise must be answerable: every case has to
diagnose its own cause from the generated series, and the model answer has to earn
full marks on the same rubric the learner is scored against.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import app  # noqa: E402
from ma import kpi  # noqa: E402

# Dates are entered in local time; CI runs in UTC, so allow one day of clock difference.
CLOCK_TOLERANCE = timedelta(days=1)


def case(case_id):
    return kpi.case_by_id(case_id)


# ---------------------------------------------------------------- the case file

def test_five_cases_load():
    assert len(kpi.cases()) == 5


def test_case_ids_are_unique():
    ids = [c.id for c in kpi.cases()]
    assert len(ids) == len(set(ids))


def test_case_by_id_finds_each_case():
    for c in kpi.cases():
        assert kpi.case_by_id(c.id).id == c.id


def test_true_cause_is_always_an_option():
    for c in kpi.cases():
        assert c.cause_code in c.option_codes, c.id


def test_every_option_explains_itself():
    for c in kpi.cases():
        for option in c.options:
            assert len(option.why) > 20, (c.id, option.code)


def test_four_action_elements_each_with_keywords_and_a_reason():
    for c in kpi.cases():
        assert len(c.elements) == 4, c.id
        for element in c.elements:
            assert element.keywords, (c.id, element.code)
            assert len(element.why) > 20, (c.id, element.code)


def test_sources_are_https_and_dated():
    for c in kpi.cases():
        assert c.source_url.startswith("https://"), c.id
        checked = date.fromisoformat(c.last_verified)
        assert checked <= date.today() + CLOCK_TOLERANCE, c.id


def test_cases_are_labelled_synthetic():
    for c in kpi.cases():
        assert "synthetic" in c.source_title.lower(), c.id


def test_verified_flag_is_present():
    for c in kpi.cases():
        assert c.verified.strip(), c.id


def test_question_is_a_question():
    for c in kpi.cases():
        assert c.question.strip().endswith("?"), c.id


def test_action_prompt_asks_for_the_plan():
    for c in kpi.cases():
        assert len(c.action_prompt) > 30, c.id


# ---------------------------------------------------------------- the series

def test_series_covers_twelve_months_split_at_the_shift():
    months = kpi.diagnose(case("k1")).months
    assert len(months) == kpi.MONTHS == 12
    before = [m for m in months if m.phase == "before"]
    after = [m for m in months if m.phase == "after"]
    assert len(before) == 6 and len(after) == 6
    assert months[kpi.SHIFT_INDEX - 1].phase == "after"


def test_series_is_deterministic():
    assert kpi.series(case("k3")) == kpi.series(case("k3"))


def test_every_metric_has_a_signal():
    signals = kpi.compare(kpi.diagnose(case("k1")).months)
    assert [s.key for s in signals] == [m.key for m in kpi.METRICS]


def test_flat_metrics_are_not_signals():
    flat = {s.key for s in kpi.compare(kpi.diagnose(case("k1")).months) if s.flat}
    # A step-therapy change moves authorisation, not the covered lives or the net price.
    assert {"lives", "net"} <= flat


def test_step_therapy_case_doubles_pa_volume():
    signals = {s.key: s for s in kpi.compare(kpi.diagnose(case("k1")).months)}
    assert signals["pa"].delta > 0.5
    assert signals["lives"].flat


def test_rebate_case_moves_price_without_moving_volume():
    signals = {s.key: s for s in kpi.compare(kpi.diagnose(case("k2")).months)}
    assert signals["net"].delta < -0.1
    assert signals["pa"].flat and signals["lives"].flat


# ---------------------------------------------------------------- the diagnosis

def test_each_case_diagnoses_its_own_cause():
    for c in kpi.cases():
        assert kpi.diagnose(c).correct_rank == 1, c.id


def test_the_true_cause_beats_the_runner_up():
    for c in kpi.cases():
        ranking = kpi.diagnose(c).ranking
        assert ranking[0].cause.code == c.cause_code, c.id
        assert ranking[0].score > ranking[1].score, c.id


def test_agreement_prefers_a_matching_signature():
    signals = {s.key: s for s in kpi.compare(kpi.diagnose(case("k1")).months)}
    step = kpi.CAUSE_BY_CODE["step_therapy"]
    hub = kpi.CAUSE_BY_CODE["hub_friction"]
    assert kpi.agreement(signals["pa"], step) > kpi.agreement(signals["pa"], hub)


def test_ranking_explains_itself():
    for hypothesis in kpi.diagnose(case("k4")).ranking:
        assert hypothesis.because.strip()


# ---------------------------------------------------------------- the scoring

def test_perfect_answer_scores_full_marks():
    c = case("k1")
    answer = ("Fills fall and PA volume doubles while approvals drop — this is a step therapy criteria "
              "change, not a price move, because net price is flat. Recommend a criteria campaign and "
              "monthly approval tracking.")
    result = kpi.assess(c, "step_therapy", answer)
    assert result.correct
    assert result.score == pytest.approx(100)
    assert result.verdict == "Interview-ready read"


def test_every_model_action_covers_all_elements():
    for c in kpi.cases():
        result = kpi.assess(c, c.cause_code, c.model_action)
        assert result.missing == (), c.id
        assert result.score == pytest.approx(100), c.id


def test_empty_answer_keeps_only_the_barrier_points():
    result = kpi.assess(case("k1"), "step_therapy", "")
    assert result.covered == ()
    assert result.score == pytest.approx(60)


def test_wrong_barrier_is_marked_wrong():
    c = case("k1")
    wrong = next(code for code in c.option_codes if code != c.cause_code)
    result = kpi.assess(c, wrong, c.model_action)
    assert result.correct is False
    assert result.findings


def test_wrong_barrier_caps_the_action_points():
    c = case("k1")
    wrong = next(code for code in c.option_codes if code != c.cause_code)
    result = kpi.assess(c, wrong, c.model_action)
    assert result.missing == ()
    assert result.score == pytest.approx(40)


def test_unrelated_text_earns_no_action_points():
    result = kpi.assess(case("k2"), "contract_rebate", "zqx wibble frobnicate " * 10)
    assert result.covered == ()


def test_over_budget_answer_is_flagged():
    c = case("k1")
    result = kpi.assess(c, "step_therapy", "volume " * (kpi.MAX_ACTION_WORDS + 5))
    assert any("word" in (f.title + f.message).lower() for f in result.findings)


def test_assessment_is_deterministic():
    c = case("k5")
    first = kpi.assess(c, c.cause_code, c.model_action)
    second = kpi.assess(c, c.cause_code, c.model_action)
    assert (first.score, first.verdict, first.covered) == (second.score, second.verdict, second.covered)


def test_words_counts_whitespace_separated_tokens():
    assert kpi.words("  one two   three ") == 3
    assert kpi.words("") == 0


# ---------------------------------------------------------------- presentation

def test_tiles_cover_the_reported_metrics():
    tiles = kpi.tiles(kpi.diagnose(case("k1")).months)
    # Covered lives is context rather than a KPI, so it is not tiled.
    assert len(tiles) == 6
    assert all(tile["key"] in kpi.METRIC_BY_KEY for tile in tiles)
    assert len({tile["key"] for tile in tiles}) == len(tiles)


def test_indexed_series_is_rebased_to_one_hundred():
    rows = kpi.indexed(kpi.diagnose(case("k1")).months)
    baseline, after = rows[:6], rows[6:]
    keys = [key for key in baseline[0] if key != "Month"]
    for key in keys:
        mean = sum(row[key] for row in baseline) / len(baseline)
        assert mean == pytest.approx(100, abs=0.5), (key, mean)
    # The chart has to show the shift, and the metric that did not move has to stay flat.
    moves = {key: max(abs(row[key] - 100) for row in after) for key in keys}
    assert max(moves.values()) > 5
    assert moves["Net price per TRx"] < 2


def test_table_rows_are_one_per_month():
    assert len(kpi.table_rows(kpi.diagnose(case("k2")).months)) == 12


def test_markdown_carries_the_verdict():
    c = case("k3")
    result = kpi.assess(c, c.cause_code, c.model_action)
    markdown = kpi.case_markdown(c, result)
    assert result.verdict in markdown
    assert c.headline in markdown


# ---------------------------------------------------------------- the nav

def test_module_is_in_the_nav():
    assert "kpi" in app.MODULES
    assert app.MODULE_LABELS["kpi"] == "Access KPI dashboard"


# --- review fixes -------------------------------------------------------------
def test_mix_shift_keeps_per_life_rates_flat_and_still_ranks_first():
    case = kpi.case_by_id("k3")
    signals = {s.key: s for s in kpi.compare(kpi.series(case))}
    assert signals["trx"].flat and signals["pa"].flat          # per 1,000 lives
    assert abs(signals["lives"].delta - 0.25) < 0.03
    assert kpi.diagnose(case).ranking[0].code == "mix_shift"
    assert "fills up 22%" not in case.model_action


def test_approval_drop_is_described_in_points_not_a_fifth():
    k1 = kpi.case_by_id("k1")
    signals = {s.key: s for s in kpi.compare(kpi.series(k1))}
    assert abs(signals["approval"].delta + 0.20) < 0.02        # absolute points
    assert "a fifth" not in k1.evidence_note
    assert all("by a fifth" not in o.why for o in kpi.case_by_id("k4").options)


def test_part_d_case_does_not_recommend_manufacturer_copay_support():
    k5 = kpi.case_by_id("k5")
    assert k5.segment == "Medicare Part D"
    assert "first-fill copay support" not in k5.model_action
    assert "copay cards are not" in k5.model_action


def test_every_model_action_scores_full_marks_and_cases_are_labelled_synthetic():
    for case in kpi.cases():
        a = kpi.assess(case, case.cause_code, case.model_action)
        assert a.correct and not a.missing, case.id
        assert kpi.words(case.model_action) <= kpi.MAX_ACTION_WORDS, case.id
        assert "synthetic" in case.source_title and "/blob/main/" in case.source_url
