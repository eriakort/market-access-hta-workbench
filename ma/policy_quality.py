"""Claim-level provenance quality checks for policy and HTA content.

A URL being present is not evidence that it supports the claim. This module
separates source authority, metadata completeness and review freshness. It
intentionally never promotes a claim to factually verified merely because its
URL belongs to an official organisation.
"""
from __future__ import annotations

from datetime import date
from urllib.parse import urlsplit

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
VALID_VERIFICATION = {"yes", "partial", "no"}


def _parsed_https_url(value: str):
    url = str(value or "").strip()
    if not url or any(char.isspace() for char in url):
        return None
    try:
        parsed = urlsplit(url)
        if (parsed.scheme.lower() != "https" or not parsed.hostname
                or parsed.username is not None or parsed.password is not None):
            return None
        _ = parsed.port
        return parsed
    except ValueError:
        return None


def source_tier(url: str) -> str:
    """Classify a well-formed HTTPS URL by publisher domain."""
    parsed = _parsed_https_url(url)
    if parsed is None:
        return "missing" if not str(url or "").strip() else "unclassified"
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
            date_error = checked.isoformat() != raw_date or checked > today
            age_days = (today - checked).days
        except ValueError:
            date_error = True

    if (not url or not title or not raw_date or date_error or tier in {"missing", "unclassified"}
            or (verified and verified not in VALID_VERIFICATION)):
        status = "Missing or invalid provenance"
    elif age_days is not None and age_days > STALE_AFTER_DAYS:
        status = "Stale — recheck"
    elif verified == "no":
        status = "Not verified"
    elif verified == "partial":
        status = "Partially verified — check claim scope"
    elif tier == "secondary":
        status = "Secondary source — corroborate"
    else:
        status = "Primary source listed — verify claim scope"

    return {
        "source_tier": tier,
        "age_days": age_days,
        "status": status,
        "metadata_complete": bool(
            url and title and raw_date and not date_error
            and tier not in {"missing", "unclassified"}
            and (not verified or verified in VALID_VERIFICATION)
        ),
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
                "source_title": str(record.get("source_title", "")),
                "source_tier": result["source_tier"],
                "last_verified": str(record.get("last_verified", "")),
                "age_days": result["age_days"],
                "review_status": result["status"],
                "metadata_complete": result["metadata_complete"],
                "claim_verified": False,
                "source_url": str(record.get("source_url", "")),
                "classification": str(record.get("benchmark_type", "")),
            })
    return pd.DataFrame(rows)


def validate_policy_datasets(markets: pd.DataFrame, thresholds: pd.DataFrame,
                             today: date | None = None) -> None:
    """Fail fast when the policy CSVs contradict their own provenance metadata."""
    today = today or date.today()
    market_required = {
        "market", "obesity_reimbursement_status", "source_title", "source_url",
        "last_verified", "verified",
    }
    threshold_required = {
        "market", "low", "high", "currency", "note", "benchmark_type",
        "source_title", "source_url", "last_verified", "verified",
    }
    for name, frame, required in (
        ("hta_markets.csv", markets, market_required),
        ("thresholds.csv", thresholds, threshold_required),
    ):
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"{name}: missing required columns {sorted(missing)}")
        if frame["market"].duplicated().any():
            raise ValueError(f"{name}: market rows must be unique")
        invalid_status = set(frame["verified"].astype(str).str.lower()) - VALID_VERIFICATION
        if invalid_status:
            raise ValueError(f"{name}: invalid verification status {sorted(invalid_status)}")
        for record in frame.fillna("").to_dict("records"):
            checked = assess_record(record, today=today)
            status = str(record.get("verified", "")).lower()
            if status == "yes" and (
                not checked["metadata_complete"] or checked["source_tier"] != "primary"
            ):
                raise ValueError(
                    f"{name}: {record.get('market', 'unknown')} is marked verified "
                    "without complete primary-source provenance"
                )
    allowed_types = {
        "official_threshold_range", "illustrative_nonbinding", "teaching_proxy",
        "informal_nonbinding_reference", "no_fixed_threshold", "reference_points",
    }
    invalid_types = set(thresholds["benchmark_type"]) - allowed_types
    if invalid_types:
        raise ValueError(f"thresholds.csv: unknown benchmark_type {sorted(invalid_types)}")
    for record in thresholds.to_dict("records"):
        low, high = str(record.get("low", "")).strip(), str(record.get("high", "")).strip()
        if bool(low) != bool(high):
            raise ValueError(f"thresholds.csv: {record['market']} must provide both low and high or neither")
        if low:
            try:
                if float(low) < 0 or float(high) < float(low):
                    raise ValueError
            except ValueError:
                raise ValueError(f"thresholds.csv: invalid range for {record['market']}") from None
        if record["benchmark_type"] == "no_fixed_threshold" and (low or high):
            raise ValueError(
                f"thresholds.csv: {record['market']} is classified as no fixed threshold but has numeric bounds"
            )
        if record["benchmark_type"] == "teaching_proxy" and record["verified"] == "yes":
            raise ValueError("thresholds.csv: a teaching proxy cannot be marked fully verified")

def review_summary(queue: pd.DataFrame) -> dict[str, int]:
    """Counts for the policy-quality dashboard; claim verification remains manual."""
    if queue.empty:
        return {"records": 0, "primary": 0, "secondary": 0, "unverified": 0, "stale": 0}
    statuses = queue["review_status"]
    return {
        "records": int(len(queue)),
        "primary": int((queue["source_tier"] == "primary").sum()),
        "secondary": int((queue["source_tier"] == "secondary").sum()),
        "unverified": int((statuses != "Primary source listed — verify claim scope").sum()),
        "stale": int(statuses.str.startswith("Stale").sum()),
    }
