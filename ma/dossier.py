"""Dossier evidence workflow: traceable claims, evidence gaps and submission gates.

The module checks completeness and provenance hygiene, not scientific truth.
A URL or a completed field never establishes that a study supports a claim.
"""
from dataclasses import dataclass
from datetime import date
from typing import Iterable
from urllib.parse import urlsplit


@dataclass(frozen=True)
class EvidenceItem:
    evidence_id: str
    claim: str
    domain: str
    population: str
    comparator: str
    outcome: str
    result: str
    certainty: str
    source_title: str
    source_url: str
    publication_date: str
    verification_status: str
    owner: str = ""


@dataclass(frozen=True)
class EvidenceFinding:
    evidence_id: str
    severity: str
    code: str
    message: str


@dataclass(frozen=True)
class EvidenceAudit:
    findings: tuple[EvidenceFinding, ...]
    complete_items: int
    total_items: int
    stale_items: int
    unverified_items: int

    @property
    def ready_items(self) -> int:
        return max(0, self.complete_items - self.stale_items - self.unverified_items)


REQUIRED_FIELDS = (
    "claim", "domain", "population", "comparator", "outcome", "result",
    "certainty", "source_title", "source_url", "publication_date",
)
VALID_VERIFICATION = {"verified", "needs review", "not verified"}
STALE_AFTER_DAYS = 1095


def _parse_date(value: str):
    raw = str(value).strip()
    try:
        parsed = date.fromisoformat(raw)
        return parsed if parsed.isoformat() == raw else None
    except (TypeError, ValueError):
        return None


def _valid_https_url(value: str) -> bool:
    """Reject malformed, insecure, credential-bearing and whitespace URLs."""
    url = str(value or "").strip()
    if not url or any(char.isspace() for char in url):
        return False
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme.lower() == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and parsed.port != 0
        )
    except ValueError:
        return False


def audit_evidence(items: Iterable[EvidenceItem], *, as_of: date | None = None) -> EvidenceAudit:
    """Check traceability fields, URL hygiene, dates, IDs and review status."""
    today = as_of or date.today()
    findings = []
    complete = stale = unverified = 0
    rows = list(items)
    seen_ids = set()

    for index, item in enumerate(rows, start=1):
        key = str(item.evidence_id or "").strip() or f"row-{index}"
        if key in seen_ids:
            findings.append(EvidenceFinding(key, "high", "duplicate-id",
                                            "Evidence IDs must be unique; assign a distinct ID to this record."))
        seen_ids.add(key)

        missing = [field for field in REQUIRED_FIELDS
                   if not str(getattr(item, field, "") or "").strip()]
        if missing:
            findings.append(EvidenceFinding(key, "high", "missing-fields",
                                            "Missing: " + ", ".join(missing)))
        else:
            complete += 1

        url = str(item.source_url or "").strip()
        if url and not _valid_https_url(url):
            findings.append(EvidenceFinding(key, "high", "url-hygiene",
                                            "Source URL must be a valid HTTPS link without whitespace or embedded credentials."))

        raw_publication_date = str(item.publication_date or "").strip()
        pub_date = _parse_date(raw_publication_date)
        if raw_publication_date and pub_date is None:
            findings.append(EvidenceFinding(key, "high", "invalid-date",
                                            "Publication date must be a valid calendar date in YYYY-MM-DD format."))
        elif pub_date and (pub_date - today).days > 0:
            findings.append(EvidenceFinding(key, "high", "future-date",
                                            "Publication date is in the future; verify the record."))
        elif pub_date and (today - pub_date).days > STALE_AFTER_DAYS:
            stale += 1
            findings.append(EvidenceFinding(key, "medium", "stale-record",
                                            "Evidence record is over three years old; check for updates."))

        status = str(item.verification_status or "").strip().casefold()
        if status not in VALID_VERIFICATION:
            unverified += 1
            findings.append(EvidenceFinding(key, "high", "invalid-verification-status",
                                            "Use one of: verified, needs review, or not verified."))
        elif status != "verified":
            unverified += 1
            findings.append(EvidenceFinding(key, "high" if status == "not verified" else "medium",
                                            "verification-required",
                                            "Claim-to-source support has not been fully verified."))

    return EvidenceAudit(tuple(findings), complete, len(rows), stale, unverified)


def submission_gates(items: Iterable[EvidenceItem], *, methods_complete: bool,
                     economic_model_reviewed: bool, country_pathway_confirmed: bool,
                     as_of: date | None = None) -> dict:
    """Return explicit gates; never infer scientific validity from record completeness."""
    rows = list(items)
    audit = audit_evidence(rows, as_of=as_of)
    gates = {
        "Evidence register populated": len(rows) > 0,
        "All evidence records complete": audit.complete_items == audit.total_items and bool(rows),
        "Claim-to-source verification complete": audit.unverified_items == 0 and bool(rows),
        "No stale evidence records": audit.stale_items == 0 and bool(rows),
        "No unresolved evidence-quality findings": not audit.findings and bool(rows),
        "Methods and analysis plan reviewed": bool(methods_complete),
        "Economic model independently reviewed": bool(economic_model_reviewed),
        "Country pathway and comparator confirmed": bool(country_pathway_confirmed),
    }
    return {
        "gates": gates,
        "passed": sum(gates.values()),
        "total": len(gates),
        "ready": all(gates.values()),
        "audit": audit,
    }


def dossier_markdown(*, product: str, indication: str, market: str, comparator: str,
                     objective: str, items: Iterable[EvidenceItem], gates: dict) -> str:
    """Create a reviewable Markdown dossier working file with explicit limitations."""
    rows = list(items)
    audit = audit_evidence(rows)
    lines = [
        f"# Evidence and submission plan — {product or 'Product'}", "",
        f"- **Indication:** {indication or 'Not specified'}",
        f"- **Market:** {market or 'Not specified'}",
        f"- **Comparator:** {comparator or 'Not specified'}",
        f"- **Submission objective:** {objective or 'Not specified'}", "",
        "## Executive evidence position",
        "Draft this section only after confirming the target population, decision problem and evidence hierarchy.",
        "", "## Evidence register",
        "| ID | Claim | Domain | Population | Comparator | Outcome/result | Certainty | Source | Status |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for item in rows:
        result = (item.outcome + ": " + item.result).strip(": ")
        source = f"[{item.source_title}]({item.source_url})" if item.source_url else item.source_title
        values = [item.evidence_id, item.claim, item.domain, item.population, item.comparator,
                  result, item.certainty, source, item.verification_status]
        lines.append("| " + " | ".join(str(v or "—").replace("|", "\\|").replace("\n", " ") for v in values) + " |")
    lines += ["", "## Submission readiness gates"]
    for name, passed in gates.items():
        lines.append(f"- [{'x' if passed else ' '}] {name}")
    lines += ["", "## Evidence-quality findings",
              f"- {len(audit.findings)} unresolved finding(s); {audit.stale_items} stale record(s); "
              f"{audit.unverified_items} unverified record(s)."]
    if audit.findings:
        lines += ["", "| Evidence ID | Severity | Finding |", "|---|---|---|"]
        for finding in audit.findings:
            message = finding.message.replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {finding.evidence_id} | {finding.severity.upper()} | {message} |")
    else:
        lines.append("- No evidence-register hygiene findings detected.")
    lines += [
        "", "## Critical interpretation note",
        "Completeness, source authority and verification status are process controls; they do not prove "
        "that a study is unbiased, applicable to the target population, or supportive of the stated claim. "
        "Review study design, risk of bias, indirectness, imprecision, consistency and external validity.",
        "", "## Review actions", "- Resolve every high-severity finding.",
        "- Confirm the cited source supports the exact claim, population, comparator and outcome.",
        "- Reconcile clinical evidence, economic assumptions, budget impact and the requested access position.",
    ]
    return "\n".join(lines) + "\n"
