"""Practice progress: case scores, question-bank boxes, quiz results, notes and knowledge tests.

The account layer persists supported progress sections through the signed-in
user's JWT and database RLS. JSON import/export remains available for portability.
"""
import json
from datetime import datetime, timezone

VERSION = 1
MAX_BOX = 3  # Leitner boxes: 1 = review soon, 3 = known


def empty_progress():
    return {"version": VERSION, "cases": {}, "questions": {}, "quiz": {}, "mission_notes": {},
            "tests": [], "competencies": {}}


def record_case(progress, case_id, scores, notes=""):
    """Store a rubric score (dict criterion -> 1..4) for a case attempt."""
    for k, v in scores.items():
        if not isinstance(v, int) or not 1 <= v <= 4:
            raise ValueError(f"score for {k} must be an integer 1-4")
    attempts = progress["cases"].setdefault(case_id, [])
    attempts.append({"scores": dict(scores), "notes": notes,
                     "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return progress


def case_average(attempt):
    vals = list(attempt["scores"].values())
    return sum(vals) / len(vals) if vals else 0.0


def update_box(progress, question_id, knew_it):
    """Leitner step: known -> next box (max 3); not known -> back to box 1."""
    box = progress["questions"].get(question_id, 1)
    progress["questions"][question_id] = min(box + 1, MAX_BOX) if knew_it else 1
    return progress


def next_question(progress, question_ids):
    """Lowest box first; ties keep the bank's order. Unseen questions count as box 1."""
    if not question_ids:
        return None
    return min(question_ids, key=lambda q: (progress["questions"].get(q, 1), question_ids.index(q)))


def record_competency(progress, ratings):
    """Store a 1-4 self-rating per competency statement.

    Idempotent on purpose: the competency map re-writes the current answers on every
    render, so re-rating a statement replaces it rather than appending history.
    """
    clean = {}
    for key, value in (ratings or {}).items():
        if not isinstance(value, int) or not 1 <= value <= 4:
            raise ValueError(f"rating for {key} must be an integer 1-4")
        clean[key] = value
    progress["competencies"] = clean
    return progress


def to_json(progress):
    return json.dumps(progress, indent=2, ensure_ascii=False)


def from_json(text):
    """Parse an uploaded progress file, keeping only known sections."""
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ValueError("Not a Workbench progress file (version 1).")
    out = empty_progress()
    for key in ("cases", "questions", "quiz", "mission_notes", "competencies"):
        if isinstance(data.get(key), dict):
            out[key] = data[key]
    # Self-ratings must be integers 1-4; anything else in a hand-edited file is dropped.
    out["competencies"] = {k: v for k, v in out["competencies"].items()
                           if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 4}
    if isinstance(data.get("tests"), list):  # added later; older files simply have no tests
        out["tests"] = [t for t in data["tests"] if isinstance(t, dict)]
    return out
