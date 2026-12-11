"""Traceable HTA committee objection and response management.

Readiness is a workflow control, not a prediction of committee acceptance.
Evidence links indicate traceability only; they do not prove that a response
is scientifically sufficient or that a committee will agree with it.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Sequence


STATUSES = ("Open", "In progress", "Response drafted", "Accepted", "Closed", "Deferred")
IMPACTS = ("Critical", "High", "Moderate", "Low")


@dataclass(frozen=True)
class CommitteeObjection:
    objection_id: str
    topic: str
    committee_question: str
    impact: str
    status: str
    owner: str
    due_date: str = ""
    response: str = ""
    evidence_ids: str = ""
    resolution_note: str = ""


@dataclass(frozen=True)
class ObjectionFinding:
    code: str
    severity: str
    objection_id: str
    message: str
    action: str


@dataclass(frozen=True)
class ObjectionAssessment:
    total: int
    open_count: int
    overdue_count: int
    critical_high_unresolved: int
    accepted_count: int
    findings: tuple[ObjectionFinding, ...]
    ready_for_submission: bool


def _parse_date(value: str, objection_id: str) -> date | None:
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{objection_id}: due_date must be a valid ISO date (YYYY-MM-DD).")
    if parsed.isoformat() != value:
        raise ValueError(f"{objection_id}: due_date must use YYYY-MM-DD format.")
    return parsed


def assess_objections(
    objections: Sequence[CommitteeObjection],
    evidence_ids: set[str] | None = None,
    as_of: date | None = None,
) -> ObjectionAssessment:
    """Validate objection records and calculate workflow readiness."""
    today = as_of or date.today()
    known_evidence = evidence_ids or set()
    findings: list[ObjectionFinding] = []
    identifiers = [item.objection_id.strip().casefold() for item in objections]
    if any(not value for value in identifiers):
        raise ValueError("objection IDs must be non-empty.")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("objection IDs must be unique (case-insensitive).")

    open_count = overdue_count = critical_high_unresolved = accepted_count = 0
    for item in objections:
        oid = item.objection_id.strip()
        if not item.topic.strip() or not item.committee_question.strip():
            findings.append(ObjectionFinding(
                "missing-question", "high", oid,
                "Topic and committee question are required.",
                "Record the committee's concern in a specific, answerable form.",
            ))
        if item.impact not in IMPACTS:
            raise ValueError(f"{oid}: impact must be one of {', '.join(IMPACTS)}.")
        if item.status not in STATUSES:
            raise ValueError(f"{oid}: status must be one of {', '.join(STATUSES)}.")
        if not item.owner.strip():
            findings.append(ObjectionFinding(
                "missing-owner", "high", oid, "No accountable owner is assigned.",
                "Assign one accountable owner for the response.",
            ))
        due = _parse_date(item.due_date, oid)
        unresolved = item.status not in ("Accepted", "Closed", "Deferred")
        if unresolved:
            open_count += 1
            if item.impact in ("Critical", "High"):
                critical_high_unresolved += 1
        if unresolved and due is not None and due < today:
            overdue_count += 1
            findings.append(ObjectionFinding(
                "overdue", "high" if item.impact in ("Critical", "High") else "moderate",
                oid, f"Response is overdue (due {due.isoformat()}).",
                "Reconfirm the owner, recovery date and escalation route.",
            ))
        if item.status == "Accepted":
            accepted_count += 1
        if item.status in ("Response drafted", "Accepted", "Closed") and not item.response.strip():
            findings.append(ObjectionFinding(
                "missing-response", "high", oid,
                f"Status is {item.status.lower()} but no response text is recorded.",
                "Document the response and its rationale before changing status.",
            ))
        if item.status in ("Accepted", "Closed") and not item.resolution_note.strip():
            findings.append(ObjectionFinding(
                "missing-resolution", "moderate", oid,
                "A resolved item has no decision or resolution rationale.",
                "Record who accepted or closed the item and why.",
            ))
        refs = [part.strip() for part in item.evidence_ids.split(",") if part.strip()]
        unknown = sorted(set(refs) - known_evidence)
        if unknown:
            findings.append(ObjectionFinding(
                "unknown-evidence", "high", oid,
                "Evidence references are not present in the supplied evidence register: " + ", ".join(unknown),
                "Correct the evidence IDs or add the source records to the evidence register.",
            ))
        if item.status in ("Response drafted", "Accepted") and not refs:
            findings.append(ObjectionFinding(
                "no-evidence-link", "moderate", oid,
                "The response has no linked evidence-register record.",
                "Link the response to evidence records; traceability is not proof of evidential sufficiency.",
            ))

    blocking = any(
        f.severity == "high" for f in findings
    ) or critical_high_unresolved > 0
    return ObjectionAssessment(
        total=len(objections), open_count=open_count, overdue_count=overdue_count,
        critical_high_unresolved=critical_high_unresolved, accepted_count=accepted_count,
        findings=tuple(findings), ready_for_submission=not blocking,
    )


def objections_markdown(
    objections: Sequence[CommitteeObjection],
    assessment: ObjectionAssessment,
    as_of: date | None = None,
) -> str:
    """Export a reviewable response log with findings and interpretation limits."""
    today = as_of or date.today()
    lines = [
        "# HTA committee objection and response log", "",
        f"**As of:** {today.isoformat()}",
        f"**Workflow status:** {'No blocking workflow findings' if assessment.ready_for_submission else 'Further action required'}",
        f"**Items:** {assessment.total} | **Unresolved:** {assessment.open_count} | "
        f"**Overdue:** {assessment.overdue_count} | **Critical/high unresolved:** {assessment.critical_high_unresolved}",
        "",
    ]
    for item in objections:
        lines.extend([
            f"## {item.objection_id} — {item.topic}",
            f"- **Committee question:** {item.committee_question}",
            f"- **Impact / status:** {item.impact} / {item.status}",
            f"- **Owner / due:** {item.owner or 'Unassigned'} / {item.due_date or 'Not set'}",
            f"- **Evidence IDs:** {item.evidence_ids or 'None linked'}",
            "", item.response or "_No response recorded._", "",
            f"**Resolution:** {item.resolution_note or 'Not recorded'}", "",
        ])
    if assessment.findings:
        lines.extend(["## Findings", ""])
        for finding in assessment.findings:
            lines.append(f"- **{finding.severity.upper()} · {finding.objection_id} · {finding.code}:** {finding.message} Action: {finding.action}")
        lines.append("")
    lines.extend([
        "---", "",
        "Workflow readiness checks completeness, ownership, dates, status and evidence-register references only. "
        "It does not assess clinical validity, statistical adequacy, economic validity, fair balance, or the "
        "likelihood of committee acceptance. Evidence IDs establish traceability, not support for a claim. "
        "Scientific, health-economic, legal and local-market review remain necessary.", "",
    ])
    return "\n".join(lines)


def objection_to_dict(item: CommitteeObjection) -> dict:
    return asdict(item)
