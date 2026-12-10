"""Dataset-level provenance controls for the policy records shipped with the app."""
from pathlib import Path

import pandas as pd

from ma.policy_quality import (
    assess_record, audit_policy_sources, source_tier, validate_policy_datasets,
)

DATA = Path(__file__).resolve().parents[1] / "data"


def read(name):
    return pd.read_csv(DATA / name, dtype=str, keep_default_na=False)


def test_threshold_dataset_has_explicit_classification_and_provenance_fields():
    thresholds = read("thresholds.csv")
    required = {
        "market", "low", "high", "currency", "note", "benchmark_type",
        "source_title", "source_url", "last_verified", "verified",
    }
    assert required <= set(thresholds.columns)
    assert thresholds["market"].is_unique
    assert thresholds["benchmark_type"].ne("").all()


def test_markets_without_a_fixed_threshold_do_not_show_numeric_thresholds():
    thresholds = read("thresholds.csv")
    no_fixed = thresholds[thresholds["benchmark_type"] == "no_fixed_threshold"]
    assert len(no_fixed) >= 3
    assert no_fixed["low"].eq("").all()
    assert no_fixed["high"].eq("").all()
    assert no_fixed["verified"].eq("no").all()


def test_teaching_proxy_is_not_presented_as_an_smc_threshold():
    thresholds = read("thresholds.csv").set_index("market")
    scotland = thresholds.loc["Scotland (SMC)"]
    assert scotland["benchmark_type"] == "teaching_proxy"
    assert scotland["verified"] == "partial"
    assert source_tier(scotland["source_url"]) == "primary"
    assert "teaching proxy" in scotland["note"].lower()


def test_explicitly_verified_policy_records_have_complete_primary_provenance():
    datasets = [
        read("hta_markets.csv"),
        read("thresholds.csv"),
    ]
    for frame in datasets:
        for record in frame[frame["verified"] == "yes"].to_dict("records"):
            result = assess_record(record)
            assert result["metadata_complete"]
            assert result["source_tier"] == "primary"
            assert result["status"] == "Primary source listed — verify claim scope"


def test_full_policy_audit_keeps_all_claims_unverified_and_exposes_threshold_type():
    queue = audit_policy_sources(
        read("hta_markets.csv"), read("thresholds.csv"),
        read("jca_facts.csv"), read("policy_quiz.csv"),
    )
    assert not queue["claim_verified"].any()
    assert queue["record_type"].value_counts()["Threshold"] == 9
    assert set(queue.loc[queue["record_type"] == "Threshold", "classification"]) >= {
        "official_threshold_range", "teaching_proxy", "no_fixed_threshold",
    }
    assert queue["metadata_complete"].any()


def test_production_policy_datasets_pass_runtime_validation():
    validate_policy_datasets(read("hta_markets.csv"), read("thresholds.csv"))


def test_runtime_validation_rejects_verified_rows_without_primary_provenance():
    markets = read("hta_markets.csv")
    thresholds = read("thresholds.csv")
    thresholds.loc[thresholds["market"] == "England (NICE)", "source_url"] = ""
    try:
        validate_policy_datasets(markets, thresholds)
    except ValueError as exc:
        assert "verified without complete primary-source provenance" in str(exc)
    else:
        raise AssertionError("Invalid verified threshold row should be rejected")


def test_runtime_validation_rejects_numeric_bounds_for_no_threshold_market():
    markets = read("hta_markets.csv")
    thresholds = read("thresholds.csv")
    thresholds.loc[thresholds["market"] == "Germany (G-BA)", "low"] = "20000"
    thresholds.loc[thresholds["market"] == "Germany (G-BA)", "high"] = "30000"
    try:
        validate_policy_datasets(markets, thresholds)
    except ValueError as exc:
        assert "no fixed threshold" in str(exc)
    else:
        raise AssertionError("No-fixed-threshold market must not carry numeric bounds")
