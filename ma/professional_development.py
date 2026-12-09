"""Professional development framework and evidence-backed mastery assessment.

The competency statements are original Workbench operationalisations, not verbatim
ISPOR framework content. Ratings are not credentials: mastery requires reviewable
work-product evidence and a defensible rubric score.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_PATH = ROOT / "data" / "professional_competencies.csv"
FRAMEWORK_SOURCE = "https://www.ispor.org/heor-resources/heor-competencies-framework"
FRAMEWORK_DOMAINS = (
    "Business Management", "Career Development", "Clinical Outcomes",
    "Communication and Influence", "Economic Evaluation",
    "Epidemiology and Public Health", "Health Policy and Regulatory",
    "Health Service Delivery", "Health Technology Assessment",
    "Statistics and Data Science", "Organizational Practices",
    "Patient-Centered Research", "Study Approaches",
)
LEVELS = {
    1: "Aware",
    2: "Can explain",
    3: "Can execute independently",
    4: "Can defend, challenge and advise",
}
REQUIRED_COLUMNS = (
    "competency_id", "domain", "competency", "proficiency_1", "proficiency_2",
    "proficiency_3", "proficiency_4", "evidence_example", "module_key", "weight",
    "source_title", "source_url", "last_verified", "verified",
)


@dataclass(frozen=True)
class Competency:
    id: str
    domain: str
    statement: str
    levels: tuple[str, str, str, str]
    evidence_example: str
    module: str
    weight: int
    source_title: str
    source_url: str
    last_verified: str
    verified: str


@dataclass(frozen=True)
class Assessment:
    exposure: bool = False
    demonstration: str = ""
    mastery_evidence: str = ""
    rubric: tuple[int, int, int, int] = (0, 0, 0, 0)


def load_framework(path: str | Path | None = None) -> tuple[Competency, ...]:
    path = Path(path or FRAMEWORK_PATH)
    rows: list[Competency] = []
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        missing = [column for column in REQUIRED_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name}: missing columns {', '.join(missing)}")
        for line, row in enumerate(reader, start=2):
            cid = (row.get("competency_id") or "").strip()
            domain = (row.get("domain") or "").strip()
            if not cid or domain not in FRAMEWORK_DOMAINS:
                raise ValueError(f"{path.name} row {line}: invalid id or domain")
            try:
                weight = int(row["weight"])
                date.fromisoformat(row["last_verified"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{path.name} row {line}: invalid weight or verification date") from exc
            if not 1 <= weight <= 3:
                raise ValueError(f"{path.name} row {line}: weight must be 1-3")
            if not (row["source_url"].startswith("https://") and row["source_url"] == FRAMEWORK_SOURCE):
                raise ValueError(f"{path.name} row {line}: unexpected or insecure source")
            if row["verified"] not in {"yes", "partial", "no"}:
                raise ValueError(f"{path.name} row {line}: verified must be yes, partial or no")
            levels = tuple(row[f"proficiency_{n}"].strip() for n in range(1, 5))
            if any(not level for level in levels) or not row["evidence_example"].strip():
                raise ValueError(f"{path.name} row {line}: proficiency and evidence fields are required")
            rows.append(Competency(
                cid, domain, row["competency"].strip(), levels,
                row["evidence_example"].strip(), row["module_key"].strip(), weight,
                row["source_title"].strip(), row["source_url"].strip(),
                row["last_verified"].strip(), row["verified"].strip(),
            ))
    ids = [row.id for row in rows]
    if not rows or len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: framework is empty or contains duplicate competency ids")
    missing_domains = set(FRAMEWORK_DOMAINS) - {row.domain for row in rows}
    if missing_domains:
        raise ValueError(f"{path.name}: missing domains: {', '.join(sorted(missing_domains))}")
    return tuple(rows)


def assessment_state(item: Assessment) -> str:
    """Progression is evidence-gated; module visits do not affect the state."""
    if item.mastery_evidence.strip() and len(item.mastery_evidence.strip()) >= 80:
        if len(item.rubric) == 5 and all(isinstance(score, int) and 1 <= score <= 4 for score in item.rubric):
            if min(item.rubric) >= 3 and sum(item.rubric) / 5 >= 3.25:
                return "mastery"
    if len(item.demonstration.strip()) >= 40:
        return "demonstrated"
    if item.exposure:
        return "exposed"
    return "not_started"


def assess_all(framework: tuple[Competency, ...], assessments: dict[str, Assessment]) -> dict:
    counts = {state: 0 for state in ("not_started", "exposed", "demonstrated", "mastery")}
    by_domain = {}
    for competency in framework:
        state = assessment_state(assessments.get(competency.id, Assessment()))
        counts[state] += 1
        by_domain.setdefault(competency.domain, {key: 0 for key in counts})[state] += 1
    total = len(framework) or 1
    # A weighted progress indicator, explicitly not a certification or hiring score.
    earned = counts["exposed"] + 2 * counts["demonstrated"] + 3 * counts["mastery"]
    score = round(100 * earned / (3 * total))
    return {"counts": counts, "by_domain": by_domain, "progress_score": score, "total": len(framework)}


def policy_data_quality(path: str | Path | None = None, as_of: date | None = None) -> list[dict]:
    """Audit provenance across threshold, market-status, JCA and policy-quiz datasets.

    This is a metadata audit, not a claim that the linked policy content has been
    independently re-verified against the source.
    """
    import csv
    as_of = as_of or date.today()
    datasets = [(Path(path), "thresholds")] if path else [
        (ROOT / "data" / "thresholds.csv", "thresholds"),
        (ROOT / "data" / "hta_markets.csv", "hta_markets"),
        (ROOT / "data" / "jca_facts.csv", "jca_facts"),
        (ROOT / "data" / "policy_quiz.csv", "policy_quiz"),
    ]
    findings = []
    for file_path, dataset in datasets:
        with file_path.open(newline="", encoding="utf-8") as stream:
            for index, row in enumerate(csv.DictReader(stream), start=1):
                note = (row.get("note") or "").lower()
                url = (row.get("source_url") or "").strip()
                verified = (row.get("verified") or "not recorded").lower()
                last = (row.get("last_verified") or "").strip()
                record = row.get("market") or row.get("id") or row.get("topic") or f"row {index}"
                category = "policy_fact"
                if dataset == "thresholds":
                    category = "official_requirement"
                    # Explicit statements that no threshold exists take precedence
                    # over generic mentions of negotiation or teaching assumptions.
                    if any(term in note for term in ("no fixed", "no formal", "negotiation", "added benefit")):
                        category = "no_fixed_threshold"
                    elif any(term in note for term in ("benchmark", "proxy", "implicit", "not formal", "no published", "reference point")):
                        category = "indicative_benchmark"
                    elif any(term in note for term in ("teaching", "illustrative", "assumption")):
                        category = "illustrative_assumption"
                elif dataset == "hta_markets":
                    category = "market_status"
                elif dataset == "jca_facts":
                    category = "hta_policy_fact"
                age_days = None
                if last:
                    try:
                        age_days = (as_of - date.fromisoformat(last)).days
                    except ValueError:
                        age_days = None
                issues = []
                if not url:
                    issues.append("missing source URL")
                elif not url.startswith("https://"):
                    issues.append("source URL is not HTTPS")
                if not last:
                    issues.append("missing verification date")
                elif age_days is None or age_days < 0:
                    issues.append("invalid verification date")
                elif age_days > 180:
                    issues.append(f"stale ({age_days} days since verification)")
                if verified == "not recorded":
                    issues.append("verification status not recorded")
                elif verified != "yes":
                    issues.append(f"verification status: {verified}")
                if dataset == "thresholds" and category != "official_requirement":
                    issues.append(category.replace("_", " "))
                findings.append({
                    "dataset": dataset, "market": row.get("market", ""),
                    "record": record, "classification": category,
                    "source_url": url, "last_verified": last,
                    "verified": verified, "age_days": age_days,
                    "issues": issues, "needs_review": bool(issues),
                })
    return findings

EVIDENCE_PLAN_TEMPLATE = (
    {"id": "EP-01", "workstream": "Clinical and comparative evidence", "question": "What is the decision-relevant clinical benefit versus the relevant comparator?", "methods": "RCT appraisal; SLR/NMA or anchored ITC where justified", "deliverable": "Comparative evidence strategy and PICO matrix", "competencies": ["CO-01", "HTA-02", "SDS-02", "SA-02"]},
    {"id": "EP-02", "workstream": "Economic value and affordability", "question": "Does the intervention represent value and remain affordable under plausible scenarios?", "methods": "CEA; BIA; PSA; structural and scenario analysis", "deliverable": "Model analysis plan, validated model and budget impact report", "competencies": ["EE-01", "EE-02", "EE-03", "HSD-02"]},
    {"id": "EP-03", "workstream": "Real-world evidence", "question": "Will effectiveness, safety, utilisation and persistence generalise to routine care?", "methods": "Target trial emulation or fit-for-purpose observational design", "deliverable": "RWE protocol and analysis plan", "competencies": ["EP-02", "SDS-01", "SA-03", "HP-03"]},
    {"id": "EP-04", "workstream": "Patient-centred outcomes", "question": "Are outcomes meaningful to patients and captured with fit-for-purpose instruments?", "methods": "PRO psychometrics; utility evidence; patient preference research", "deliverable": "PRO evidence plan and instrument justification", "competencies": ["PCR-01", "PCR-02", "PCR-03", "CO-03"]},
    {"id": "EP-05", "workstream": "HTA and payer requirements", "question": "What evidence will each decision-maker require, and where do requirements diverge?", "methods": "Country HTA analysis; PICO scoping; payer research", "deliverable": "HTA evidence map and payer value dossier outline", "competencies": ["HTA-01", "HTA-02", "HP-01", "HP-02"]},
    {"id": "EP-06", "workstream": "Governance and delivery", "question": "Can the programme deliver credible evidence on time, within budget and with auditability?", "methods": "Integrated workplan; vendor oversight; QA; risk and decision logs", "deliverable": "Governance plan, RACI, timeline and evidence register", "competencies": ["BM-01", "BM-03", "OP-01", "OP-02", "HP-03"]},
)


def build_evidence_plan(product: str, indication: str, decision: str, market: str) -> dict:
    if not all(value.strip() for value in (product, indication, decision, market)):
        raise ValueError("Product, indication, decision and target market are required.")
    return {
        "product": product.strip(), "indication": indication.strip(),
        "decision": decision.strip(), "market": market.strip(),
        "workstreams": [dict(item) for item in EVIDENCE_PLAN_TEMPLATE],
        "assumptions": ["Confirm target population and comparator with the decision-maker.",
                        "Validate local requirements and current policy before submission.",
                        "Classify each input as sourced fact, estimate or illustrative assumption."],
        "created_for": "Learning simulation; not a regulatory or payer submission.",
    }


MASTERY_RUBRIC = (
    ("Scientific and methodological quality", "Methods fit the question; assumptions and limitations are explicit."),
    ("Decision relevance", "Evidence addresses the payer, HTA or business decision and relevant population."),
    ("Analytical execution", "Calculations, data handling, validation and sensitivity analyses are reproducible."),
    ("Interpretation and judgement", "Conclusions are proportionate to evidence and uncertainty."),
    ("Communication and defence", "Recommendation is concise, coherent and withstands informed challenge."),
)
