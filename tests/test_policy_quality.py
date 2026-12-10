from datetime import date

import pandas as pd

from ma.policy_quality import (
    assess_record, audit_policy_sources, review_summary, source_tier,
)


def test_primary_source_domains_are_classified():
    assert source_tier("https://www.nice.org.uk/guidance") == "primary"
    assert source_tier("https://eur-lex.europa.eu/legal-content/EN/TXT/") == "primary"


def test_secondary_source_is_not_mistaken_for_verification():
    result = assess_record({
        "source_url": "https://www.npr.org/article",
        "source_title": "News report",
        "last_verified": "2026-12-01",
        "verified": "yes",
    }, today=date(2026, 12, 10))
    assert result["source_tier"] == "secondary"
    assert result["status"] == "Secondary source — corroborate"
    assert result["claim_verified"] is False


def test_primary_source_still_requires_claim_scope_review():
    result = assess_record({
        "source_url": "https://www.cms.gov/policy",
        "source_title": "CMS policy",
        "last_verified": "2026-12-01",
        "verified": "yes",
    }, today=date(2026, 12, 10))
    assert result["status"] == "Primary source listed — verify claim scope"
    assert result["claim_verified"] is False


def test_partial_verification_is_not_promoted_by_primary_url():
    result = assess_record({
        "source_url": "https://www.cms.gov/policy",
        "source_title": "CMS policy",
        "last_verified": "2026-12-01",
        "verified": "partial",
    }, today=date(2026, 12, 10))
    assert result["status"] == "Partially verified — check claim scope"


def test_stale_source_is_flagged_even_if_marked_verified():
    result = assess_record({
        "source_url": "https://www.nice.org.uk/guidance",
        "source_title": "NICE",
        "last_verified": "2025-01-01",
        "verified": "yes",
    }, today=date(2026, 12, 10))
    assert result["status"] == "Stale — recheck"


def test_missing_or_invalid_metadata_is_flagged():
    for record in (
        {"source_url": "", "source_title": "Missing", "last_verified": "2026-12-01"},
        {"source_url": "http://nice.org.uk", "source_title": "Insecure", "last_verified": "2026-12-01"},
        {"source_url": "https://nice.org.uk", "source_title": "Future", "last_verified": "2027-01-01"},
    ):
        result = assess_record(record, today=date(2026, 12, 10))
        assert result["status"] == "Missing or invalid provenance"


def test_policy_audit_covers_all_four_data_sets():
    empty = pd.DataFrame()
    markets = pd.DataFrame([{
        "market": "US", "obesity_reimbursement_status": "Example",
        "source_title": "CMS", "source_url": "https://cms.gov", "last_verified": "2026-12-01",
        "verified": "yes",
    }])
    thresholds = pd.DataFrame([{
        "market": "US", "note": "Illustrative", "source_title": "",
        "source_url": "", "last_verified": "", "verified": "no",
    }])
    jca = pd.DataFrame([{
        "topic": "Scope", "fact": "Example", "source_title": "EUR-Lex",
        "source_url": "https://eur-lex.europa.eu/law", "last_verified": "2026-12-01",
    }])
    quiz = pd.DataFrame([{
        "id": "q1", "question": "Example?", "source_title": "NPR",
        "source_url": "https://npr.org/story", "last_verified": "2026-12-01",
        "verified": "yes",
    }])
    queue = audit_policy_sources(markets, thresholds, jca, quiz, today=date(2026, 12, 10))
    assert len(queue) == 4
    assert set(queue["record_type"]) == {"Market status", "Threshold", "EU JCA fact", "Policy quiz"}
    assert review_summary(queue)["secondary"] == 1
    assert not queue["claim_verified"].any()
