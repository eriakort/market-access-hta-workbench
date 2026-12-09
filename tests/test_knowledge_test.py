import json
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import REPO_ROOT  # noqa: E402

from ma import knowledge_test as kt  # noqa: E402
from ma import progress as prog  # noqa: E402
from ma.interview import PATHS, QUESTIONS, SENIOR_IDS, level_of  # noqa: E402
from ma.senior_questions import SENIOR_QUESTIONS  # noqa: E402

APP = str(REPO_ROOT / "app.py")
SENIOR_CATS = {"Modelling & methods", "HTA strategy", "Pricing & contracting", "RWE & evidence planning",
               "Leadership"}


def test_senior_bank_shape():
    assert len(SENIOR_QUESTIONS) == 50
    ids = [q[0] for q in QUESTIONS]
    assert len(ids) == len(set(ids))
    for qid, cat, paths, text, points in SENIOR_QUESTIONS:
        assert cat in SENIOR_CATS
        assert paths and set(paths) <= set(PATHS[1:])
        assert text.endswith(("?", "."))
        assert len(points) >= 3 and all(p.strip() for p in points)
        assert level_of(qid) == "Senior"
    assert {q[1] for q in SENIOR_QUESTIONS} == SENIOR_CATS
    assert level_of(QUESTIONS[0][0]) == "Core"
    assert set(q[0] for q in SENIOR_QUESTIONS) <= SENIOR_IDS


def test_bank_size_and_market_access_focus():
    from ma.access_questions import ACCESS_QUESTIONS
    assert len(QUESTIONS) >= 150
    assert len(ACCESS_QUESTIONS) >= 90
    access_cats = {"Access fundamentals", "Europe: country systems", "Global: country systems",
                   "US market access", "Launch & access strategy", "Negotiation & payer engagement",
                   "Pricing & contracting", "HTA strategy"}
    # market access content is the majority of the bank
    assert sum(q[1] in access_cats for q in QUESTIONS) > len(QUESTIONS) / 2
    for qid, cat, paths, text, points, level in ACCESS_QUESTIONS:
        assert cat in access_cats
        assert level in ("Core", "Senior") and level_of(qid) == level
        assert paths and set(paths) <= set(PATHS[1:])
        assert text.endswith(("?", "."))
        assert len(points) >= 3 and all(p.strip() for p in points)


def test_draw():
    ids = [q[0] for q in QUESTIONS]
    d = kt.draw(ids, 10, seed=1)
    assert len(d) == len(set(d)) == 10 and set(d) <= set(ids)
    assert kt.draw(ids, 10, seed=1) == d
    assert len(kt.draw(ids[:3], 10)) == 3


def test_score_by_hand():
    qs = [("a", "X", [], "A?", ["1", "2", "3", "4"]), ("b", "Y", [], "B?", ["1", "2"])]
    res = kt.score(qs, {"a": [True, True, True, False], "b": [False]})
    assert res["overall"] == pytest.approx(3 / 6)
    assert res["by_category"] == {"X": 0.75, "Y": 0.0}
    assert res["weak"] == ["b"]
    assert [r["covered"] for r in res["rows"]] == [3, 0]


def test_progress_round_trip_with_tests():
    p = prog.empty_progress()
    res = kt.score([("a", "X", [], "A?", ["1", "2"])], {"a": [True, False]})
    kt.record(p, res, "Senior", "Pharma")
    back = prog.from_json(prog.to_json(p))
    assert back["tests"][0]["score"] == 0.5 and back["tests"][0]["level"] == "Senior"
    old = json.dumps({"version": 1, "questions": {"q": 2}})
    assert prog.from_json(old)["tests"] == []


def test_full_test_flow_in_app():
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["nav"] = "interview"
    at.run()
    at.select_slider(key="kt_n").set_value(5).run()
    at.button(key="kt_start").click().run()
    assert not at.exception
    state = at.session_state["kt"]
    assert len(state["ids"]) == 5 and all(i in SENIOR_IDS for i in state["ids"])
    for i in range(5):
        at.button(key=f"kt_rev_{state['run']}_{i}").click().run()
        qid = at.session_state["kt"]["ids"][i]
        at.checkbox(key=f"kt_{state['run']}_{qid}_0").check().run()
        at.button(key=f"kt_next_{state['run']}_{i}").click().run()
        assert not at.exception
    assert at.session_state["kt"]["done"]
    tests = at.session_state["progress"]["tests"]
    by_id = {q[0]: q for q in QUESTIONS}
    total_points = sum(len(by_id[q][4]) for q in state["ids"])
    # one ticked point per question must survive moving on to the next question
    assert len(tests) == 1 and tests[0]["questions"] == 5
    assert tests[0]["score"] == pytest.approx(round(5 / total_points, 3))
    at.button(key=f"kt_review_{state['run']}").click().run()
    assert not at.exception
    assert any(v == 1 for v in at.session_state["progress"]["questions"].values())
