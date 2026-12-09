"""Competency map: the diagnosis and the four-week plan have to be deterministic and defensible."""
from datetime import date

import pytest

import helpers  # noqa: F401  (repo root on sys.path; imports app in bare mode)

import app  # noqa: E402
from ma import competencies as comp  # noqa: E402
from ma.progress import empty_progress, from_json, record_competency, to_json  # noqa: E402

START = date(2026, 1, 5)


@pytest.fixture(scope="module")
def rows():
    return comp.load()


def test_statements_load(rows):
    assert len(rows) == 21


def test_six_domains(rows):
    assert len(comp.group_by_domain(rows)) == 6


def test_ids_are_unique(rows):
    assert len({s.id for s in rows}) == len(rows)


def test_every_statement_maps_to_a_real_module(rows):
    for s in rows:
        assert s.module in app.MODULES, s.id


def test_every_statement_is_sourced_and_dated(rows):
    for s in rows:
        assert s.source_url.startswith("https://")
        date.fromisoformat(s.last_verified)


def test_weights_stay_in_range(rows):
    assert {s.weight for s in rows} <= {1, 2, 3}
    assert any(s.weight == 3 for s in rows)


def test_unrated_counts_as_a_gap(rows):
    diag = comp.diagnose(rows, {})
    assert diag.score == 0
    assert diag.band == "Early"
    assert len(diag.weak) == len(rows)
    assert len(diag.unrated) == len(rows)
    assert diag.rated_count == 0


def test_full_marks_is_interview_ready(rows):
    diag = comp.diagnose(rows, {s.id: 4 for s in rows})
    assert diag.score == 100
    assert diag.band == "Interview-ready"
    assert diag.weak == ()
    assert len(diag.strengths) == len(rows)


def test_half_marks_scores_fifty(rows):
    assert comp.diagnose(rows, {s.id: 2 for s in rows}).score == 50


def test_junk_ratings_are_treated_as_unrated(rows):
    diag = comp.diagnose(rows, {rows[0].id: "4", rows[1].id: 5, rows[2].id: 0, rows[3].id: None})
    assert diag.rated_count == 0


def test_domain_scores_are_percentages(rows):
    diag = comp.diagnose(rows, {s.id: 3 for s in rows})
    assert all(0 <= d.score <= 100 for d in diag.by_domain)
    assert sum(d.total for d in diag.by_domain) == len(rows)
    assert all(d.band for d in diag.by_domain)


def test_weak_statements_are_ordered_by_weight(rows):
    weak = comp.diagnose(rows, {s.id: 1 for s in rows}).weak
    weights = [s.weight for s in weak]
    assert weights == sorted(weights, reverse=True)
    assert weights[0] == 3


def test_weakest_domain_is_listed_first(rows):
    ratings = {s.id: 4 for s in rows}
    for s in rows:
        if s.domain == "Economic evaluation":
            ratings[s.id] = 1
    assert comp.diagnose(rows, ratings).weak_domains[0].domain == "Economic evaluation"


def test_diagnosis_is_deterministic(rows):
    ratings = {s.id: 3 for s in rows}
    assert comp.diagnose(rows, ratings) == comp.diagnose(rows, ratings)


def test_plan_is_four_weeks_of_five_blocks(rows):
    plan = comp.build_plan(rows, {}, start=START)
    assert plan.weeks == 4
    assert len(plan.blocks) == 20
    assert plan.minutes == 300
    assert {b.minutes for b in plan.blocks} == {15}
    assert [b.week for b in plan.blocks] == sorted(b.week for b in plan.blocks)


def test_every_fourth_block_is_retrieval(rows):
    plan = comp.build_plan(rows, {}, start=START)
    kinds = [b.kind for b in plan.blocks]
    assert kinds.count("review") == 5
    for idx, block in enumerate(plan.blocks, start=1):
        assert block.kind == ("review" if idx % 4 == 0 else "study")


def test_retrieval_blocks_carry_numeric_cards(rows):
    plan = comp.build_plan(rows, {}, start=START)
    reviews = [b for b in plan.blocks if b.kind == "review"]
    assert reviews
    for block in reviews:
        assert block.module == comp.REVIEW_MODULE
        assert block.cards and block.title == comp.REVIEW_TITLE
        assert not block.focus


def test_plan_interleaves_modules(rows):
    plan = comp.build_plan(rows, {}, start=START)
    study = [b.module for b in plan.blocks if b.kind == "study"]
    assert len(set(study)) >= 3
    assert all(a != b for a, b in zip(study, study[1:]))


def test_plan_targets_the_gap_first(rows):
    ratings = {s.id: 4 for s in rows}
    target = next(s for s in rows if s.weight == 3)
    ratings[target.id] = 1
    plan = comp.build_plan(rows, ratings, start=START)
    first = next(b for b in plan.blocks if b.kind == "study")
    assert first.module == target.module
    assert first.title == target.text


def test_plan_is_deterministic(rows):
    ratings = {s.id: 2 for s in rows}
    assert comp.build_plan(rows, ratings, start=START) == comp.build_plan(rows, ratings, start=START)


def test_numeric_cards_cover_the_thresholds():
    cards = comp.numeric_cards()
    assert cards
    assert all(c["id"].startswith("threshold:") for c in cards)
    assert any("England" in c["id"] for c in cards)


def test_review_queue_puts_the_lowest_box_first():
    cards = [{"id": "a", "prompt": "A?", "answer": "1"}, {"id": "b", "prompt": "B?", "answer": "2"}]
    state = {"questions": {"a": 3, "b": 1}}
    assert [c["id"] for c in comp.review_queue(cards, state, limit=2)] == ["b", "a"]


def test_review_queue_handles_empty_progress():
    cards = [{"id": "a", "prompt": "A?", "answer": "1"}]
    assert comp.review_queue(cards, {}, limit=1)[0]["id"] == "a"


def test_markdown_export_names_every_week(rows):
    plan = comp.build_plan(rows, {}, start=START)
    md = comp.plan_markdown(plan, comp.diagnose(rows, {}), {"hta": "HTA comparator"})
    for week in (1, 2, 3, 4):
        assert f"### Week {week}" in md
    assert "2026-01-05" in md
    assert "ISPOR" in md
    assert "HTA comparator" in md


def test_progress_roundtrip_keeps_competencies():
    progress = empty_progress()
    record_competency(progress, {"hp.payer_mechanics": 3})
    assert from_json(to_json(progress))["competencies"] == {"hp.payer_mechanics": 3}


def test_invalid_rating_is_rejected():
    with pytest.raises(ValueError):
        record_competency(empty_progress(), {"x": 5})


def test_malformed_row_is_rejected(tmp_path):
    path = tmp_path / "competencies.csv"
    path.write_text("domain,competency,statement_id,weight,module_key,why_it_matters\nA,b,c,2,hta,why\n")
    with pytest.raises(ValueError):
        comp.load(path)



# --- review fixes -------------------------------------------------------------
def test_cards_keep_caveats_for_unofficial_ranges():
    from ma.competencies import numeric_cards
    cards = {c["id"]: c for c in numeric_cards()}
    smc = cards["threshold:Scotland (SMC)"]
    assert "teaching proxy" in smc["answer"] and "not an official" in smc["answer"]
    assert "Cost-effectiveness threshold" not in smc["prompt"]
    nice = cards["threshold:England (NICE)"]
    assert nice["verified"] and "not an official" not in nice["answer"]


def test_provenance_does_not_claim_ispor_wording():
    from ma.competencies import load
    for s in load():
        assert "not ISPOR's wording" in s.source_title
    jca = [s for s in load() if s.id == "eu.jca"][0]
    assert "every EU launch" not in jca.why and "2030" in jca.why


def test_progress_keeps_tests_and_competencies_and_sanitises():
    import json
    from ma import progress as prog
    p = prog.empty_progress()
    assert p["tests"] == [] and p["competencies"] == {}
    raw = json.dumps({"version": 1, "competencies": {"ee.icer": 3, "bad": 9, "worse": "4", "flag": True},
                      "tests": [{"score": 0.5}]})
    back = prog.from_json(raw)
    assert back["competencies"] == {"ee.icer": 3}
    assert back["tests"] == [{"score": 0.5}]


def test_ratings_survive_leaving_the_page():
    from streamlit.testing.v1 import AppTest
    from helpers import REPO_ROOT, navigate
    at = AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=60).run()
    navigate(at, "competency")
    at.radio(key="comp_ee.icer").set_value(3).run()
    assert at.session_state["progress"]["competencies"]["ee.icer"] == 3
    navigate(at, "hta")
    navigate(at, "competency")
    assert not at.exception
    assert at.radio(key="comp_ee.icer").value == 3
    assert at.session_state["progress"]["competencies"]["ee.icer"] == 3
