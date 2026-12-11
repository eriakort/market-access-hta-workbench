"""Deterministic evidence-synthesis planning checks.

These helpers structure search and study-selection work; they do not execute
database searches, replace a registered protocol, or establish transitivity.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence


PICO_FIELDS = ("population", "intervention", "comparator", "outcomes")


def build_search_strategy(pico: Mapping[str, str], databases: Sequence[str] = ()) -> dict:
    """Build a transparent Boolean draft from user-supplied PICO concepts."""
    missing = [field for field in PICO_FIELDS if not str(pico.get(field, "")).strip()]
    if missing:
        raise ValueError(f"Missing PICO concepts: {', '.join(missing)}")
    groups = []
    for field in PICO_FIELDS:
        terms = [term.strip() for term in str(pico[field]).split(";") if term.strip()]
        if not terms:
            raise ValueError(f"At least one search term is required for {field}")
        groups.append("(" + " OR ".join(f'"{term}"' for term in terms) + ")")
    dbs = [str(db).strip() for db in databases if str(db).strip()]
    return {
        "query": " AND ".join(groups),
        "databases": dbs,
        "concepts": {field: [t.strip() for t in str(pico[field]).split(";") if t.strip()]
                     for field in PICO_FIELDS},
        "limitations": [
            "Draft only: validate controlled vocabulary, syntax and field tags in each database.",
            "Add protocol-defined synonyms, study-design filters and date/language limits only when justified.",
            "Do not treat this generated string as a completed or reproducible systematic search.",
        ],
    }


@dataclass(frozen=True)
class PrismaCounts:
    identified_databases: int
    identified_other: int
    duplicates_removed: int
    title_abstract_excluded: int
    reports_not_retrieved: int
    full_text_excluded: int


def reconcile_prisma(counts: PrismaCounts) -> dict:
    """Reconcile a PRISMA-style flow and reject impossible stage counts."""
    values = counts.__dict__
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    identified = counts.identified_databases + counts.identified_other
    if counts.duplicates_removed > identified:
        raise ValueError("duplicates removed cannot exceed records identified")
    screened = identified - counts.duplicates_removed
    if counts.title_abstract_excluded > screened:
        raise ValueError("title/abstract exclusions cannot exceed records screened")
    sought = screened - counts.title_abstract_excluded
    if counts.reports_not_retrieved > sought:
        raise ValueError("reports not retrieved cannot exceed reports sought")
    assessed = sought - counts.reports_not_retrieved
    if counts.full_text_excluded > assessed:
        raise ValueError("full-text exclusions cannot exceed reports assessed")
    included = assessed - counts.full_text_excluded
    return {
        "identified": identified,
        "duplicates_removed": counts.duplicates_removed,
        "records_screened": screened,
        "title_abstract_excluded": counts.title_abstract_excluded,
        "reports_sought": sought,
        "reports_not_retrieved": counts.reports_not_retrieved,
        "reports_assessed": assessed,
        "full_text_excluded": counts.full_text_excluded,
        "studies_included": included,
        "reconciled": True,
    }


def triage_anchored_itc(trial_a: Mapping, trial_b: Mapping) -> dict:
    """Screen anchored ITC comparability domains; expert review remains required."""
    findings = []
    a_comp = str(trial_a.get("comparator", "")).strip().casefold()
    b_comp = str(trial_b.get("comparator", "")).strip().casefold()
    if not a_comp or not b_comp or a_comp != b_comp:
        findings.append(("critical", "No shared comparator",
                         "The trials do not identify the same common comparator; an anchored Bucher comparison is not supported."))
    for field, label in (
        ("population", "Population definition"),
        ("outcome", "Outcome definition"),
        ("effect_measure", "Effect measure"),
        ("follow_up", "Follow-up horizon"),
    ):
        av, bv = str(trial_a.get(field, "")).strip(), str(trial_b.get(field, "")).strip()
        if not av or not bv:
            findings.append(("high", f"{label} missing", "Record and compare this design feature before selecting an indirect comparison."))
        elif av.casefold() != bv.casefold():
            findings.append(("high", f"{label} differs", f"Trial A: {av}; Trial B: {bv}. Assess clinical and methodological consequences."))
    mods_a = {str(x).strip().casefold() for x in trial_a.get("effect_modifiers", []) if str(x).strip()}
    mods_b = {str(x).strip().casefold() for x in trial_b.get("effect_modifiers", []) if str(x).strip()}
    if not mods_a or not mods_b:
        findings.append(("high", "Effect modifiers not mapped",
                         "Identify prognostic factors and treatment-effect modifiers in both trials."))
    elif mods_a != mods_b:
        findings.append(("high", "Effect-modifier coverage differs",
                         "Compare distributions and availability; matching labels alone cannot establish balance."))
    if any(level == "critical" for level, _, _ in findings):
        status = "Not currently anchored"
    elif findings:
        status = "Requires substantive justification"
    else:
        status = "No structural mismatch detected"
    return {
        "status": status,
        "findings": [{"severity": s, "title": t, "detail": d} for s, t, d in findings],
        "guardrail": (
            "This is a screening aid, not proof of transitivity or exchangeability. "
            "Review effect-modifier distributions, protocol differences, risk of bias, "
            "estimand alignment and network connectivity before analysis."
        ),
    }
