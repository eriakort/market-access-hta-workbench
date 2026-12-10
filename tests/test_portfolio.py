from ma.portfolio import PORTFOLIO_SCHEMA_VERSION, validate_portfolio

KNOWN = {"CO-01", "HTA-01"}


def test_valid_version_two_portfolio():
    result = validate_portfolio({
        "schema_version": PORTFOLIO_SCHEMA_VERSION,
        "competencies": {"CO-01": {"exposure": True, "rubric": [3, 3, 4, 3, 3]}},
        "development_targets": {"HTA-01": {"current_level": 2, "target_level": 4}},
        "integrated_evidence_plan": None,
    }, KNOWN)
    assert result["valid"]
    assert result["data"]["competencies"]["CO-01"]["exposure"] is True


def test_legacy_version_one_without_schema_is_supported():
    result = validate_portfolio({"competencies": {}, "development_targets": {}}, KNOWN)
    assert result["valid"]
    assert result["data"]["schema_version"] == PORTFOLIO_SCHEMA_VERSION


def test_unknown_competency_is_rejected_instead_of_silently_dropped():
    result = validate_portfolio({"competencies": {"OLD-99": {"exposure": True}}}, KNOWN)
    assert not result["valid"]
    assert any("OLD-99" in error for error in result["errors"])


def test_invalid_rubric_rejected():
    result = validate_portfolio({"competencies": {"CO-01": {"rubric": [4, 4, True, 4, 4]}}}, KNOWN)
    assert not result["valid"]


def test_invalid_dates_and_non_boolean_exposure_rejected():
    result = validate_portfolio({"competencies": {"CO-01": {
        "exposure": "yes", "evidence_date": "2026/12/10",
    }}}, KNOWN)
    assert not result["valid"]


def test_invalid_target_levels_rejected():
    result = validate_portfolio({"development_targets": {
        "CO-01": {"current_level": 0, "target_level": 5},
    }}, KNOWN)
    assert not result["valid"]


def test_non_object_and_unsupported_schema_rejected():
    assert not validate_portfolio([], KNOWN)["valid"]
    assert not validate_portfolio({"schema_version": 99}, KNOWN)["valid"]


def test_unknown_fields_rejected():
    result = validate_portfolio({"competencies": {}, "unexpected": True}, KNOWN)
    assert not result["valid"]
