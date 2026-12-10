"""Tests for traceable evidence and dossier submission gates."""
from datetime import date

from ma.dossier import EvidenceItem, audit_evidence, submission_gates, dossier_markdown


def item(**overrides):
    values = dict(
        evidence_id="E-01", claim="Treatment improves outcome X", domain="Clinical efficacy",
        population="Adults with condition X", comparator="Standard care", outcome="Overall survival",
        result="HR 0.78 (95% CI 0.65–0.94)", certainty="Moderate",
        source_title="Published phase III trial", source_url="https://pubmed.ncbi.nlm.nih.gov/123",
        publication_date="2025-01-15", verification_status="verified", owner="Medical",
    )
    values.update(overrides)
    return EvidenceItem(**values)


def test_complete_verified_record_has_no_findings():
    result = audit_evidence([item()], as_of=date(2026, 1, 1))
    assert result.complete_items == 1
    assert result.unverified_items == 0
    assert result.stale_items == 0
    assert not result.findings


def test_missing_claim_context_is_flagged():
    result = audit_evidence([item(population="", comparator="")], as_of=date(2026, 1, 1))
    finding = next(f for f in result.findings if f.code == "missing-fields")
    assert "population" in finding.message
    assert "comparator" in finding.message


def test_insecure_malformed_and_credential_urls_are_blocking():
    for url in ("http://example.org/study", "https://example.org/a b",
                "https://user:secret@example.org/study", "https:///missing-host"):
        result = audit_evidence([item(source_url=url)], as_of=date(2026, 1, 1))
        assert "url-hygiene" in {f.code for f in result.findings}


def test_unverified_source_is_counted_and_blocks_verification():
    result = audit_evidence([item(verification_status="not verified")], as_of=date(2026, 1, 1))
    assert "verification-required" in {f.code for f in result.findings}
    assert result.unverified_items == 1


def test_invalid_verification_status_is_blocking():
    result = audit_evidence([item(verification_status="approved")], as_of=date(2026, 1, 1))
    assert "invalid-verification-status" in {f.code for f in result.findings}
    assert result.unverified_items == 1


def test_duplicate_evidence_ids_are_blocking():
    result = audit_evidence([item(), item(claim="A second claim")], as_of=date(2026, 1, 1))
    assert "duplicate-id" in {f.code for f in result.findings}


def test_stale_evidence_is_flagged_after_three_years():
    result = audit_evidence([item(publication_date="2020-01-01")], as_of=date(2026, 1, 1))
    assert result.stale_items == 1
    assert "stale-record" in {f.code for f in result.findings}


def test_invalid_and_future_dates_are_flagged():
    invalid = audit_evidence([item(publication_date="15/01/2025")], as_of=date(2026, 1, 1))
    future = audit_evidence([item(publication_date="2027-01-01")], as_of=date(2026, 1, 1))
    assert "invalid-date" in {f.code for f in invalid.findings}
    assert "future-date" in {f.code for f in future.findings}


def test_all_submission_gates_must_pass_for_clean_register():
    result = submission_gates([item()], methods_complete=True, economic_model_reviewed=True,
                              country_pathway_confirmed=True, as_of=date(2026, 1, 1))
    assert result["ready"]
    assert result["passed"] == result["total"]
    assert "No unresolved evidence-quality findings" in result["gates"]


def test_invalid_url_blocks_submission_even_when_record_is_marked_verified():
    result = submission_gates([item(source_url="http://example.org/study")],
                              methods_complete=True, economic_model_reviewed=True,
                              country_pathway_confirmed=True, as_of=date(2026, 1, 1))
    assert not result["ready"]
    assert not result["gates"]["No unresolved evidence-quality findings"]


def test_future_date_blocks_submission():
    result = submission_gates([item(publication_date="2027-01-01")],
                              methods_complete=True, economic_model_reviewed=True,
                              country_pathway_confirmed=True, as_of=date(2026, 1, 1))
    assert not result["ready"]
    assert not result["gates"]["No unresolved evidence-quality findings"]


def test_unverified_record_blocks_submission_gate():
    result = submission_gates([item(verification_status="needs review")],
                              methods_complete=True, economic_model_reviewed=True,
                              country_pathway_confirmed=True, as_of=date(2026, 1, 1))
    assert not result["ready"]
    assert not result["gates"]["Claim-to-source verification complete"]


def test_empty_register_and_incomplete_methods_block_submission():
    result = submission_gates([], methods_complete=False, economic_model_reviewed=False,
                              country_pathway_confirmed=False, as_of=date(2026, 1, 1))
    assert not result["ready"]
    assert result["passed"] == 0


def test_export_contains_provenance_findings_and_limitations():
    rows = [item(source_url="http://example.org/study")]
    result = submission_gates(rows, methods_complete=True, economic_model_reviewed=True,
                              country_pathway_confirmed=True, as_of=date(2026, 1, 1))
    text = dossier_markdown(product="Product X", indication="Condition X", market="England",
                            comparator="Standard care", objective="Routine NHS access",
                            items=rows, gates=result["gates"])
    assert "Evidence register" in text
    assert "example.org" in text
    assert "Evidence-quality findings" in text
    assert "url-hygiene" not in text
    assert "do not prove" in text
