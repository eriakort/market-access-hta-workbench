import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import REPO_ROOT, app, navigate  # noqa: E402

from ma import progress as prog  # noqa: E402
from ma import quiz  # noqa: E402
from ma.interview import CASES, PATHS, QUESTIONS, RUBRIC  # noqa: E402

APP = str(REPO_ROOT / "app.py")
CLOCK_TOLERANCE = timedelta(days=1)


# ---------- Content integrity ----------
def test_cases_are_complete_and_link_to_real_modules():
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids))
    for c in CASES:
        for field in ("title", "brief", "data", "outline", "pitfalls", "modules"):
            assert c[field], (c["id"], field)
        assert set(c["paths"]) <= set(PATHS[1:])
        assert set(c["modules"]) <= set(app.MODULES), c["id"]
        assert c["prep"] > 0 and c["present"] > 0


def test_every_path_has_cases_and_questions():
    for path in PATHS[1:]:
        assert any(path in c["paths"] for c in CASES), path
        assert any(path in q[2] for q in QUESTIONS), path


def test_question_ids_unique_and_answers_present():
    ids = [q[0] for q in QUESTIONS]
    assert len(ids) == len(set(ids))
    assert all(q[4] for q in QUESTIONS)


# ---------- Quiz bank ----------
def test_quiz_bank_is_valid_sourced_and_dated():
    bank = quiz.load_quiz()
    assert len(bank) >= 15
    for _, r in bank.iterrows():
        assert date.fromisoformat(r["last_verified"]) <= date.today() + CLOCK_TOLERANCE


def test_options_are_stable_and_include_the_answer():
    bank = quiz.load_quiz()
    positions = set()
    for _, r in bank.iterrows():
        opts = quiz.options_for(r)
        assert opts == quiz.options_for(r)
        assert sorted(opts) == sorted([r["correct"], r["wrong1"], r["wrong2"], r["wrong3"]])
        positions.add(opts.index(r["correct"]))
    assert len(positions) > 1  # the right answer is not always in the same place


def test_quiz_rejects_duplicate_answers(tmp_path):
    bank = quiz.load_quiz()
    bank.loc[0, "wrong1"] = bank.loc[0, "correct"]
    p = tmp_path / "q.csv"
    bank.to_csv(p, index=False)
    with pytest.raises(ValueError, match="four different answers"):
        quiz.load_quiz(p)


def test_score():
    assert quiz.score({}) == (0, 0, 0.0)
    assert quiz.score({"a": True, "b": False}) == (1, 2, 50.0)


# ---------- Progress ----------
def test_record_case_and_average():
    p = prog.empty_progress()
    prog.record_case(p, "x", {k: 3 for k, _, _ in RUBRIC}, "notes")
    prog.record_case(p, "x", {k: 4 for k, _, _ in RUBRIC})
    assert len(p["cases"]["x"]) == 2
    assert prog.case_average(p["cases"]["x"][-1]) == 4.0
    with pytest.raises(ValueError):
        prog.record_case(p, "x", {"structure": 5})


def test_leitner_boxes_and_next_question():
    p = prog.empty_progress()
    ids = ["a", "b", "c"]
    assert prog.next_question(p, ids) == "a"
    prog.update_box(p, "a", True)
    prog.update_box(p, "a", True)
    prog.update_box(p, "a", True)
    assert p["questions"]["a"] == prog.MAX_BOX  # capped
    assert prog.next_question(p, ids) == "b"
    prog.update_box(p, "a", False)
    assert p["questions"]["a"] == 1
    assert prog.next_question(p, []) is None


def test_progress_json_round_trip_and_validation():
    p = prog.empty_progress()
    prog.record_case(p, "x", {"structure": 2})
    p["mission_notes"]["m"] = "text"
    assert prog.from_json(prog.to_json(p)) == json.loads(prog.to_json(p))
    with pytest.raises(ValueError):
        prog.from_json(json.dumps({"version": 99}))


# ---------- Flows in the app ----------
def _open(module):
    at = AppTest.from_file(APP, default_timeout=60).run()
    navigate(at, module)
    assert not at.exception
    return at


def test_saving_a_case_attempt_records_progress():
    at = _open("interview")
    next(b for b in at.button if b.label == "Save this attempt").click().run()
    assert not at.exception
    attempts = at.session_state["progress"]["cases"][CASES[0]["id"]]
    assert len(attempts) == 1 and set(attempts[0]["scores"]) == {k for k, _, _ in RUBRIC}


def test_question_bank_moves_question_between_boxes():
    at = _open("interview")
    first = QUESTIONS[0][0]
    next(b for b in at.button if b.label == "I knew it").click().run()
    assert at.session_state["progress"]["questions"][first] == 2


def test_radar_checks_an_answer_and_records_it():
    at = _open("radar")
    bank = quiz.load_quiz()
    row = bank.iloc[0]  # all topics selected by default: the quiz opens on the bank's first question
    radio = next(r for r in at.radio if r.label == "Your answer")
    radio.set_value(row["correct"]).run()
    next(b for b in at.button if b.label == "Check").click().run()
    assert not at.exception
    assert at.session_state["progress"]["quiz"][row["id"]] is True
    assert any("Correct." in s.value for s in at.success)


def test_mission_notes_survive_navigation():
    at = _open("missions")
    at.text_area[0].input("My corridor is £1,900–2,100").run()
    next(b for b in at.button if b.label == "Save notes").click().run()
    navigate(at, "hta")
    navigate(at, "missions")
    assert at.text_area[0].value == "My corridor is £1,900–2,100"
    assert not at.exception


def test_case_bank_covers_us_payer_launch_archetype():
    by_id = {case["id"]: case for case in CASES}
    case = by_id["us-oncology-payer-launch"]
    assert set(case["paths"]) == {"Pharma", "Consultancy", "Payer / HTA"}
    assert {"gtn", "pricing", "bim", "mea"} <= set(case["modules"])
    assert "channel-specific" in " ".join(case["data"])
    assert all(case[field] for field in ("brief", "data", "outline", "pitfalls"))
    assert any("double-count" in item.lower() for item in case["pitfalls"])


def test_case_bank_covers_rare_disease_and_oncology_atmp_archetypes():
    by_id = {case["id"]: case for case in CASES}
    assert {"rare-disease-orphan", "oncology-atmp-jca"} <= set(by_id)
    rare = by_id["rare-disease-orphan"]
    atmp = by_id["oncology-atmp-jca"]
    assert "single-arm" in rare["brief"]
    assert "natural-history" in " ".join(rare["data"])
    assert "Joint Clinical Assessment" in atmp["brief"]
    assert {"jca", "itc", "mea"} <= set(atmp["modules"])
    assert all(case["outline"] and case["pitfalls"] for case in (rare, atmp))
