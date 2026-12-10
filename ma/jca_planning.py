"""Outcome-level EU JCA PICO evidence planning and gap prioritisation.

This is a planning aid. It does not assess clinical validity, risk of bias,
transitivity, or whether an indirect comparison is methodologically credible.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd

EVIDENCE_OPTIONS = ("Direct comparative", "Indirect comparison feasible", "No comparative evidence")
POPULATION_OPTIONS = ("Full / prespecified subgroup", "Post-hoc subgroup", "Not studied")
MATURITY_OPTIONS = ("Mature", "Immature", "Not reported")
CERTAINTY_OPTIONS = ("High", "Moderate", "Low", "Very low", "Not assessed")
REQUIRED_COLUMNS = (
    "PICO ID", "Member States", "Population", "Comparator", "Outcome",
    "Evidence type", "Population fit", "Outcome maturity", "Certainty",
    "Key study / source", "Evidence owner", "Next action",
)


@dataclass(frozen=True)
class PlanningResult:
    rows: pd.DataFrame
    summary: dict[str, int]
    findings: tuple[str, ...]


def _clean(value) -> str:
    return "" if pd.isna(value) else str(value).strip()


def _priority(record: dict) -> tuple[str, str]:
    evidence = _clean(record.get("Evidence type"))
    fit = _clean(record.get("Population fit"))
    maturity = _clean(record.get("Outcome maturity"))
    certainty = _clean(record.get("Certainty"))

    if evidence == "No comparative evidence" or fit == "Not studied":
        return "Critical", "Evidence gap"
    if evidence == "Indirect comparison feasible":
        return "High", "Indirect comparison required"
    if fit == "Post-hoc subgroup" or maturity == "Immature" or certainty in {"Low", "Very low"}:
        return "High", "Direct evidence with material limitations"
    if maturity == "Not reported" or certainty == "Not assessed":
        return "Medium", "Direct evidence; maturity or certainty unassessed"
    if evidence == "Direct comparative" and fit == "Full / prespecified subgroup":
        return "Review", "Direct evidence identified — expert appraisal required"
    return "High", "Evidence needs clarification"


def plan_evidence(frame: pd.DataFrame) -> PlanningResult:
    """Validate and prioritise each PICO-outcome evidence record."""
    missing = set(REQUIRED_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    rows = frame.copy()
    for column in REQUIRED_COLUMNS:
        rows[column] = rows[column].map(_clean)

    findings = []
    seen = set()
    for index, record in rows.iterrows():
        required = ("PICO ID", "Population", "Comparator", "Outcome", "Evidence type",
                    "Population fit", "Outcome maturity", "Certainty")
        blank = [field for field in required if not record[field]]
        if blank:
            findings.append(f"Row {index + 1}: missing {', '.join(blank)}")
        key = tuple(record[field].casefold() for field in ("PICO ID", "Outcome"))
        if all(key) and key in seen:
            findings.append(f"Row {index + 1}: duplicate PICO ID + outcome ({record['PICO ID']} / {record['Outcome']})")
        if all(key):
            seen.add(key)
        if record["Evidence type"] and record["Evidence type"] not in EVIDENCE_OPTIONS:
            findings.append(f"Row {index + 1}: unknown evidence type '{record['Evidence type']}'")
        if record["Population fit"] and record["Population fit"] not in POPULATION_OPTIONS:
            findings.append(f"Row {index + 1}: unknown population-fit category '{record['Population fit']}'")
        if record["Outcome maturity"] and record["Outcome maturity"] not in MATURITY_OPTIONS:
            findings.append(f"Row {index + 1}: unknown outcome-maturity category '{record['Outcome maturity']}'")
        if record["Certainty"] and record["Certainty"] not in CERTAINTY_OPTIONS:
            findings.append(f"Row {index + 1}: unknown certainty category '{record['Certainty']}'")

    priorities = rows.apply(lambda row: _priority(row.to_dict()), axis=1)
    rows["Priority"] = [item[0] for item in priorities]
    rows["Assessment"] = [item[1] for item in priorities]
    counts = rows["Priority"].value_counts()
    summary = {level: int(counts.get(level, 0)) for level in ("Critical", "High", "Medium", "Review")}
    summary["PICO-outcome records"] = int(len(rows))
    summary["Distinct PICOs"] = int(rows["PICO ID"].replace("", pd.NA).nunique())
    summary["Rows with named next action"] = int((rows["Next action"] != "").sum())
    return PlanningResult(rows, summary, tuple(findings))


def export_plan_markdown(*, product: str, indication: str, frame: pd.DataFrame) -> str:
    """Export a reviewable PICO-outcome action plan without implying evidence validity."""
    result = plan_evidence(frame)
    lines = [
        f"# PICO evidence plan — {product or 'Product'}", "",
        f"- **Indication:** {indication or 'Not specified'}",
        f"- **PICO-outcome records:** {result.summary['PICO-outcome records']}",
        f"- **Distinct PICOs:** {result.summary['Distinct PICOs']}", "",
        "## Prioritised evidence map",
        "| PICO | Member States | Population | Comparator | Outcome | Evidence | Fit | Maturity | Certainty | Priority | Owner | Next action |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, row in result.rows.iterrows():
        values = [row[field] for field in (
            "PICO ID", "Member States", "Population", "Comparator", "Outcome",
            "Evidence type", "Population fit", "Outcome maturity", "Certainty",
            "Priority", "Evidence owner", "Next action",
        )]
        lines.append("| " + " | ".join(value.replace("|", "\\|").replace("\n", " ") or "—"
                                         for value in values) + " |")
    lines += ["", "## Validation findings"]
    lines.extend(f"- {finding}" for finding in result.findings) if result.findings else lines.append("- No structural findings.")
    lines += [
        "", "## Interpretation guardrails",
        "- Priority is a planning heuristic, not a GRADE assessment or a conclusion about clinical benefit.",
        "- 'Indirect comparison feasible' is a hypothesis only; assess network connectivity, transitivity, effect modifiers, estimands and data availability.",
        "- Immature outcomes require an explicit follow-up/maturity plan; do not treat immature survival as mature evidence.",
        "- Direct evidence still requires expert appraisal of risk of bias, relevance, precision, consistency and applicability.",
        "- EU JCA clinical assessment does not replace national pricing, reimbursement or implementation decisions.",
    ]
    return "\n".join(lines) + "\n"
