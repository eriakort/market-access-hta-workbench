"""Loaders for the practice-content CSVs.

Kept separate from the pages so tests can validate the same files the UI reads,
and so a page never builds its own path. Cached because the files are static.
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"


@lru_cache(maxsize=None)
def frame(name: str) -> pd.DataFrame:
    """Read one CSV as strings, so an empty cell stays empty rather than NaN."""
    path = DATA / name
    if not path.exists():
        raise FileNotFoundError(f"missing content file: {path}")
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def payer_segments() -> pd.DataFrame:
    return frame("payer_segments.csv")


def gtn_levers() -> pd.DataFrame:
    return frame("gtn_levers.csv")


def dossier_sections() -> pd.DataFrame:
    return frame("dossier_sections.csv")


def submission_markets() -> pd.DataFrame:
    return frame("submission_markets.csv")


def negotiation_archetypes() -> pd.DataFrame:
    return frame("negotiation_archetypes.csv")


def competencies() -> pd.DataFrame:
    return frame("competencies.csv")


def access_kpi_cases() -> pd.DataFrame:
    return frame("access_kpi_cases.csv")
