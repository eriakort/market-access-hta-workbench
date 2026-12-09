"""Test your knowledge: a scored mock test drawn from the question bank.

The user answers each question, reveals the key points and ticks the ones their
answer covered. The score is the share of key points covered, overall and by
category. Missed questions can be sent back to the question bank's review box.
"""
import random
from datetime import datetime, timezone

PASS_MARK = 0.6  # share of key points that counts as a solid answer (a practice benchmark, not a standard)


def draw(question_ids, n, seed=None):
    """Random sample of up to n ids, without replacement, in random order."""
    rng = random.Random(seed)
    ids = list(question_ids)
    return rng.sample(ids, min(n, len(ids)))


def score(questions, covered):
    """questions: list of bank tuples in the test; covered: dict id -> list[bool] (one per key point).

    Returns overall share, per-question rows and per-category shares.
    """
    rows = []
    for qid, cat, _paths, text, points in questions:
        ticks = list(covered.get(qid, []))[:len(points)]
        ticks += [False] * (len(points) - len(ticks))
        got = sum(bool(t) for t in ticks)
        rows.append({"id": qid, "category": cat, "question": text, "covered": got, "points": len(points),
                     "share": got / len(points) if points else 0.0})
    total_pts = sum(r["points"] for r in rows)
    overall = sum(r["covered"] for r in rows) / total_pts if total_pts else 0.0
    cats = {}
    for r in rows:
        c = cats.setdefault(r["category"], [0, 0])
        c[0] += r["covered"]
        c[1] += r["points"]
    by_category = {k: v[0] / v[1] for k, v in cats.items() if v[1]}
    return {"overall": overall, "rows": rows, "by_category": by_category,
            "weak": [r["id"] for r in rows if r["share"] < PASS_MARK]}


def record(progress, result, level, path):
    """Append a finished test to progress['tests']."""
    progress.setdefault("tests", []).append({
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "level": level, "path": path, "questions": len(result["rows"]),
        "score": round(result["overall"], 3),
        "by_category": {k: round(v, 3) for k, v in result["by_category"].items()},
    })
    return progress
