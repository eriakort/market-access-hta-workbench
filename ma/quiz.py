"""Policy Radar: sourced multiple-choice questions from data/policy_quiz.csv."""
import hashlib
from pathlib import Path

import pandas as pd

QUIZ_PATH = Path(__file__).resolve().parents[1] / "data" / "policy_quiz.csv"
REQUIRED = ["id", "topic", "question", "correct", "wrong1", "wrong2", "wrong3",
            "explanation", "source_title", "source_url", "last_verified"]


def load_quiz(path=QUIZ_PATH):
    """Load and validate the quiz bank. Every question needs a source and a date."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError(f"policy_quiz.csv: missing columns {sorted(missing)}")
    if df["id"].duplicated().any():
        raise ValueError("policy_quiz.csv: duplicate question ids")
    for _, r in df.iterrows():
        answers = [r["correct"], r["wrong1"], r["wrong2"], r["wrong3"]]
        if any(not a for a in answers) or len(set(answers)) != 4:
            raise ValueError(f"policy_quiz.csv: question {r['id']} needs four different answers")
        if not r["source_url"].startswith("https://"):
            raise ValueError(f"policy_quiz.csv: question {r['id']} needs an https source")
    return df


def options_for(row):
    """The four answers in a stable, id-dependent order (not always A = correct)."""
    answers = [row["correct"], row["wrong1"], row["wrong2"], row["wrong3"]]
    shift = int(hashlib.sha256(row["id"].encode()).hexdigest(), 16) % 4
    return answers[shift:] + answers[:shift]


def is_correct(row, answer):
    return answer == row["correct"]


def score(results):
    """results: {question id: bool}. Returns (correct, answered, percent)."""
    answered = len(results)
    correct = sum(1 for v in results.values() if v)
    return correct, answered, (100.0 * correct / answered if answered else 0.0)
