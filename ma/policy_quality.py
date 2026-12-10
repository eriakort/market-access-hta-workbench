"""Claim-level provenance quality checks for policy and HTA content.

A URL being present is not evidence that it supports the claim. This module
separates source authority, metadata completeness and review freshness. It
intentionally never promotes a claim to factually verified merely because its
URL belongs to an official organisation.
"""
from __future__ import annotations

from datetime import date, datetime
from urllib.parse import urlparse

import pandas as pd

# Official publishers/regulators and statutory sources. This is a source-tier
# heuristic, not a whitelist of factually correct pages.
PRIMARY_DOMAINS = {
    "aifa.gov.it", "canada.ca", "cda-amc.ca", "cms.gov", "ec.europa.eu",
    "eur-lex.europa.eu", "fda.gov", "g-ba.de", "gov.uk", "hse.ie",
    "medicare.gov", "ncpe.ie", "nice.org.uk", "pmprb-cepmb.gc.ca",
    "sanidad.gob.es", "sante.gouv.fr", "scottishmedicines.org.uk",
    "service-public.gouv.fr", "who.int",
}
STALE_AFTER_DAYS = 180


def source_tier(url: str) -> str:
    """Classify a URL as primary, secondary or unclassified by publisher domain."""
    value = str(url or "").strip()
    if not value:
        return "missing"
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname:
        return "unclassified"
    host = parsed.hostname.lower().removeprefix("www.")
    return "primary" if any(host == d or host.endswith("." + d) for d in PRIMARY_DOMAINS) else "secondary"


def assess_record(record, today: date | None = None) -> dict:
    """Assess provenance metadata without asserting that the underlying claim is true."""
    today = today or date.today()
    url = str(record.get("source_url", "") or "").strip()
    title = str(record.get("source_title", "") or "").strip()
    verified = str(record.get("verified", "") or "").strip().lower()
    raw_date = str(record.get("last_verified", "") or "").strip()
    tier = source_tier(url)
    age_days = None
    date_error = False
    if raw_date:
        try:
            checked = date.fromisoformat(raw_date)
            age_days = (today - checked).days
            date_error = age_days < 0
        except ValueError:
            date_error = True

    if not url or not title or not raw_date or date_error or tier == "unclassified":
        status = "Missing or invalid provenance"
    elif age_days is not None and age_days > STALE_AFTER_DAYS:
        status = "Stale — recheck"
    elif verified == "no":
        status = "Not verified"
    elif verified == "partial":
        status = "Partially verified — check claim scope"
    elif tier == "secondary":
        status = "Secondary source — corroborate"
    elif tier == "primary":
        status = "Primary source listed — verify claim scope"
    else:
        status = "Unclassified source — review"

    return {
        "source_tier": tier,
        "age_days": age_days,
        "status": status,
        "metadata_complete": bool(url and title and raw_date and not date_error),
        "claim_verified": False,
    }


def audit_policy_sources(markets: pd.DataFrame, thresholds: pd.DataFrame,
                         jca: pd.DataFrame, quiz: pd.DataFrame,
                         today: date | None = None) -> pd.DataFrame:
    """Build a consistent review queue for every policy fact exposed to learners."""
    rows = []
    specs = [
        ("Market status", markets, "market", "obesity_reimbursement_status"),
        ("Threshold", thresholds, "market", "note"),
        ("EU JCA fact", jca, "topic", "fact"),
        ("Policy quiz", quiz, "id", "question"),
    ]
    for kind, frame, key_col, claim_col in specs:
        for _, record in frame.fillna("").iterrows():
            result = assess_record(record, today=today)
            rows.append({
                "record_type": kind,
                "record": str(record.get(key_col, "")),
                "claim": str(record.get(claim_col, "")),
                "source_tier": result["source_tier"],
                "last_verified": str(record.get("last_verified", "")),
                "age_days": result["age_days"],
                "review_status": result["status"],
                "claim_verified": False,
                "source_url": str(record.get("source_url", "")),
            })
    return pd.DataFrame(rows)


def review_summary(queue: pd.DataFrame) -> dict[str, int]:
    """Counts for the policy-quality dashboard."""
    if queue.empty:
        return {"records": 0, "primary": 0, "secondary": 0, "unverified": 0, "stale": 0}
    statuses = queue["review_status"]
    return {
        "records": int(len(queue)),
        "primary": int((queue["source_tier"] == "primary").sum()),
        "secondary": int((queue["source_tier"] == "secondary").sum()),
        "unverified": int(statuses.str.contains("Not verified|Missing|Unclassified", regex=True).sum()),
        "stale": int(statuses.str.startswith("Stale").sum()),
    }
